"""Run AA's real auto-open loop against a simulated CIC clock, USB and HMI."""
from pathlib import Path
import subprocess
import tempfile

plugin = Path(__file__).resolve().parents[2]/"src/plugin"
s = (plugin/"AAPlugin.cpp").read_text()
section = s[s.index("#define AA_USB_NODE"):s.index("static volatile int g_ptt_state")]
start = section.index("/* HMI thread: a held voice button")
section = section[:start] + section[section.index("static void aux_tick() {", start):]
code = r"""
#include <cassert>
#include <cstring>
#include "aa_autoconnect.h"
namespace bmw { struct PluginApp {}; }
static bmw::PluginApp app, *g_app=&app;
typedef int (*fn_int)();
static fn_int g_aa_busy;
static volatile int g_boot_ready, g_boot_calm;
static int g_aux_job_connect,g_aa_polling,g_user_off,g_live_disp,g_l1_shown,g_aux_stop;
static int g_recover_n,g_recover_hidden,usb=1,enabled=1,mark,retry,run,watch_calls,token,pressure;
static unsigned now;
#define AAP_DIR "/aa"
#define AAP_AUTO_ON "on"
#define AAP_LIB "lib"
static unsigned mono_ms(){return now;}
static int auto_busy_control(){return 0;}
static const char* volatile g_step;
static bool file_exists(const char* p){
    if (!strcmp(p,"on"))return enabled;
    if (strstr(p,"io-usb"))return usb;
    if (strstr(p,".run"))return mark;
    if (strstr(p,".retry"))return retry;
    return true;
}
static void put_file(const char* p,const char*){if(strstr(p,".run"))mark=1;else retry=1;}
static void unlink(const char* p){if(strstr(p,".run"))mark=0;else retry=0;}
static void alog(const char*){}
static void alog_val(const char*,int){}
static void speech_apply(){}
static void dsess_apply(){}
/* a held voice button: covered by test_held_keys.py */
static volatile int g_resume_want; static void resume_hidden_aa(){g_resume_want=0;}
#define PTT_TAP_MS 120UL
static volatile unsigned long g_ptt_release_ms; static void ptt_release(void*){}
#define iba_queue(job) ((void)0)
static int idle(){return pressure ? 1 : now/2;}
static int watch(int arm){if(arm==1)++watch_calls;return arm?token:0;}
static void* dlopen(const char*,int){return &app;}
static void* dlsym(void*,const char* n){if(!strcmp(n,"cicaa_wireless"))return 0;return !strcmp(n,"cicaa_watch")?(void*)watch:(void*)idle;}
""" + section + r"""
static bool connect_aa(bmw::PluginApp*,int automatic){assert(automatic);++run;g_aa_polling=1;return true;}
static int clamp_reads; static void clamp_read(){++clamp_reads;}
int main(){
    AaAuto a;
    a.init(0);
    for(unsigned t=1000;t<60000;t+=1000)assert(!a.boot(t,-1));
    assert(a.boot(60000,-1));
    a.init(0);
    for(unsigned t=1000;t<=90000;t+=1000)assert(!a.boot(t,t/10));
    assert(!a.observe(0,1,false) && !a.observe(1999,1,false));
    assert(!a.observe(2000,2,false) && a.observe(4000,2,false));
    a.ended(4000,true,true,true);
    assert(!a.observe(4100,3,true) && !a.observe(10099,3,true) && a.observe(10100,3,true));
    a.ended(11000,false,true,false);a.ended(18000,false,true,false);
    assert(!a.observe(20000,4,false) && !a.observe(40000,4,false));
    assert(!a.observe(41000,0,false) && !a.observe(42000,5,false) && a.observe(44000,5,false));
    a.ended(45000,true,true,false);
    assert(!a.observe(46000,5,false) && !a.observe(60000,5,false));
    a.init(0);for(int i=0;i<3;i++){assert(a.can_watch(i*10000));a.observe(i*10000,-1,false);}
    assert(!a.can_watch(60000));
    /* Wi-Fi: the connection goes with the session. The phone's Exit holds until a cable or Connect; a lost one does not. */
    const int wf=0x40000000;
    a.init(0);a.ended(1000,true,true,false,true);
    assert(!a.observe(2000,0,false) && !a.observe(30000,wf|2,false) && !a.observe(60000,wf|2,false));
    assert(!a.observe(61000,7,false) && a.observe(64000,7,false));
    a.init(0);a.ended(1000,true,true,true,true);
    assert(!a.observe(2000,0,true) && !a.observe(9000,wf|3,true) && a.observe(15000,wf|3,true));
    a.init(0);a.ended(1000,false,true,false,true);assert(!a.observe(2000,0,false));
    assert(!a.observe(8000,wf|4,false) && a.observe(10000,wf|4,false));
    a.ended(11000,false,true,false,true);assert(!a.observe(12000,0,false));
    assert(!a.observe(20000,wf|5,false) && !a.observe(90000,wf|5,false));      /* twice in vain: given up */
    /* manual Connect: 5 s of calm, not before 30 s, kept once reached; automatic start still 15 s */
    a.init(0);
    for(unsigned t=1000;t<=29000;t+=1000){a.boot(t,t);assert(!a.calm);}
    a.init(0);
    for(unsigned t=1000;t<=40000;t+=1000)a.boot(t,1);
    for(unsigned t=41000;t<=44000;t+=1000){a.boot(t,t-40000);assert(!a.calm);}
    for(unsigned t=45000;t<=46000;t+=1000)assert(!a.boot(t,t-40000));
    assert(a.calm);a.boot(47000,6000);assert(a.calm && !a.ready);
    /* a transient watcher failure must not switch Autoconnect off for good */
    assert(a.can_watch(80000));
    a.observe(80000,1,false);assert(a.can_watch(81000));
    AutoWatch w;w.init(0);pressure=1;token=1;
    for(now=1000;now<=30000;now+=1000)w.poll(now);
    assert(!watch_calls && !g_aux_job_connect);
    pressure=0;
    g_manual_wait=1;
    for(;now<=44000;now+=1000)w.poll(now);
    assert(g_boot_calm && !g_boot_ready && g_manual_go && !g_manual_wait);g_manual_go=0;
    assert(!watch_calls && !g_aux_job_connect);          /* 5 s of calm are not enough any more */
    for(;now<=50000;now+=1000)w.poll(now);
    assert(g_aux_job_connect);
    token=0;aux_tick();assert(!run);
    w.poll(now);token=2;
    for(unsigned e=now+4000;now<=e;now+=1000)w.poll(now);
    assert(g_aux_job_connect);g_user_off=1;aux_tick();assert(!run);
    g_user_off=0;w.poll(now+=1000);aux_tick();assert(run==1 && mark);
    w.poll(now+=1000);auto_end(1);g_aa_polling=0;enabled=0;
    g_recover_n=2;g_recover_since=now;
    for(int i=0;i<6;i++){w.poll(now+=1000);aux_tick();}assert(run==1);
    w.poll(now+=1000);aux_tick();assert(run==2 && g_recover_n==1);
    g_aa_polling=0;g_recover_n=0;enabled=1;mark=retry=1;
    w.init(now);w.poll(now+=1000);assert(w.blocked);
    /* unplugging lifts the interrupted-start guard: the setting says it may start again */
    token=0;for(int i=0;i<9;i++)w.poll(now+=1000);
    assert(w.blocked && mark && retry);                 /* the phone was never there: nothing was unplugged */
    token=0x40000001;for(int i=0;i<9;i++){w.poll(now+=1000);token=i&1?0x40000001+i:0;}
    assert(w.blocked && mark && retry);                 /* nor does a phone that comes and goes on Wi-Fi count */
    token=3;w.poll(now+=1000);token=0;w.poll(now+=1000);w.poll(now+=1000);
    assert(!w.blocked && !mark && !retry);token=2;
    ++g_auto_reset;auto_clear_marks();w.poll(now+=1000);assert(!w.blocked);
    usb=0;w.poll(now+=1000);assert(!w.watching && !g_aux_job_connect);
    /* a CIC that stays busy: manual Connect after two minutes, never an automatic start */
    usb=1;mark=retry=0;g_boot_ready=0;g_aux_job_connect=0;watch_calls=0;pressure=1;w.init(now);
    unsigned t0=now;
    for(;now<t0+119000;)w.poll(now+=1000);
    assert(!g_boot_ready);
    for(;now<t0+300000;)w.poll(now+=1000);
    assert(g_boot_ready && !w.state.ready && !watch_calls && !g_aux_job_connect);
    /* ignition off: held back, released when it comes on; not known: as before */
    pressure=0;g_boot_ready=0;g_user_off=0;token=9;g_clamp=0;w.init(now);clamp_reads=0;
    for(unsigned e=now+90000;now<e;){w.poll(now+=1000);aux_tick();}
    assert(w.state.ready && clamp_reads==1 && !g_aa_polling && !g_aux_job_connect);
    g_clamp=1;
    for(unsigned e=now+4000;now<e;){w.poll(now+=1000);aux_tick();}
    assert(g_aa_polling);g_aa_polling=0;
    g_auto_session=1;mark=1;auto_sleep_seen();assert(!mark);
    g_auto_session=0;mark=1;auto_sleep_seen();assert(mark);
    /* HmiMain frozen: the session ends on our thread, the mark stays until the HMI thread runs again */
    g_aux_job_connect=0;g_auto_session=1;mark=1;retry=0;auto_end(0);assert(mark);
    aux_tick();assert(!mark && !g_auto_unmark);
    /* CIC restarted by itself: no automatic start this time, one try the next time, then paused */
    mark=1;token=11;g_aa_polling=0;run=0;w.init(now);
    for(unsigned e=now+300000;now<e;){w.poll(now+=1000);aux_tick();}
    assert(!run && w.blocked && !mark && retry);
    w.init(now);
    for(unsigned e=now+90000;now<e;){w.poll(now+=1000);aux_tick();}
    assert(run==1 && mark && retry);
    g_aa_polling=0;w.init(now);
    for(unsigned e=now+300000;now<e;){w.poll(now+=1000);aux_tick();}
    assert(run==1 && w.blocked);
    /* a start that went well clears both */
    auto_end(1);aux_tick();assert(!mark && !retry);
    /* the HMI executor was too slow: the job is dropped and queued again, not paused for good */
    usb=1;enabled=1;mark=retry=0;g_user_off=0;g_aa_polling=0;g_recover_n=0;token=7;
    AutoWatch w2;w2.init(now);
    w2.state.ready=1;w2.state.device=7;w2.state.since=now-3000;w2.checked=1;w2.clamp_asked=1;w2.usb_up=1;w2.usb_since=now-5000;
    g_aux_job_connect=7;g_job_since=now-25000;
    w2.poll(now+=1000);assert(!g_aux_job_connect && !w2.state.paused);
    w2.poll(now+=1000);assert(g_aux_job_connect==7 && !w2.state.paused);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/"auto.exe"
    subprocess.run(["g++","-std=c++98","-I",str(plugin),"-x","c++","-","-o",str(exe)],
                   input=code.encode(), check=True)
    subprocess.run([exe],check=True)
print("PASS cold boot, CPU, USB epochs, unplug, disconnect, manual recovery, retry and crash guards")
