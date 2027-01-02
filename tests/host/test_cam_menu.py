"""Camera guard against MENU during the PDC view: the car's loop of 2026-12-22 replayed through the real cam_tick()."""
from pathlib import Path
import subprocess
import tempfile

src = (Path(__file__).resolve().parents[2] / "src/plugin/AAPlugin.cpp").read_text()
start = src.index("static int g_cam_app = -1, g_cam_off = 0;")
guard = src[start:src.index("/* Geometry hold + fade-in", start)]
park = src[src.index("static void opt_page_open("):src.index("/* One step of the native flow (HMI thread only). */")]
code = r"""
#include <cassert>
enum { O_WRONLY=1, O_CREAT=2, O_TRUNC=4, EVENT_OPEN_AA=1 };
#define AAP_CAM_FLAG "x"
namespace bmw { struct PluginApp { int opened; void triggerEvent(int){ ++opened; } }; }
static bmw::PluginApp the_app, *g_app=&the_app;
static long now_ms=1000; static long mono_ms(){return now_ms;}
static int front=15; static int cam_app(){return front;}
static void cam_arm(){} static int aal1_state(){return 0;}
static void alog(const char*){} static void alog_val(const char*,int){}
static int open(const char*,int,int){return -1;} static void close(int){} static void unlink(const char*){}
static void tui_keys_release(const char*){} static void menu_restore(){} static void aal1_handback(const char*){}
static int hides; static void menu_hide_for_video(){++hides;}
static int g_cam_view,g_live_disp=1,g_live_user=1,g_focus_left,g_aa_polling=1,g_cam_took_aa,g_parked,g_park_want,g_l1_shown=1;
static long g_cam_gone_ms; static long g_focus_left_ms;
#define AAP_CALLVIEW_ON "callview.on"
#define AAP_PARK_FLAG "park"
enum { EVENT_MAIN=2 };
static int g_park_drop,g_user_off,g_opt_page,g_main_pending,g_hmi_show_tries=-1,g_dsp_pid=1,g_iba_mgr=1; static long g_main_ms,g_live_disp_ms;
static int projected=1; static int projection(){return projected;} static int (*g_aa_proj)()=projection;
static int switch_on; static bool file_exists(const char*){return switch_on;}
""" + guard + park + r"""
static int asked,ask_rc,obeys=1,reclaims;
static int app_front(int app){ if(app==15) return 0; assert(app==6); ++asked; if(!ask_rc&&obeys) front=6; return ask_rc; }
static void call_audio_reclaim(){++reclaims;}
static void run(int app,int ms){ front=app; for(;ms>0;ms-=250){ now_ms+=250; cam_tick(); } }
static void lose(int app){ run(app,250); g_live_user=0; g_focus_left=1; g_focus_left_ms=now_ms; }
static void reset(){ g_live_disp=g_live_user=1; g_park_want=g_parked=g_focus_left=0; the_app.opened=hides=0; run(15,5000); }
/* "Calls: stay in AA": one HMI tick as auto_tick() does it, the camera guard, then the park */
static void tick(){ if(g_live_user) g_park_want=0; /* the poll thread */ now_ms+=100; cam_tick(); park_tick(&the_app); }
static void ticks(int n){ while(n-->0) tick(); }
static void focus_loss(){ g_live_user=0; g_focus_left=1; g_park_want=1; g_focus_left_ms=now_ms; }
static void fresh(){ g_live_disp=g_live_user=g_l1_shown=g_aa_polling=projected=obeys=1; ask_rc=g_focus_left=g_park_want=g_parked=g_user_off=g_opt_page=g_main_pending=0;
    front=6; now_ms+=60000; ticks(3); asked=reclaims=the_app.opened=hides=0; }
static int calls_now=-1; static int phone_call(){return calls_now;}
static void calls(){
    switch_on=1;
    /* the CIC follows: the picture never goes, the page is opened again, once */
    fresh(); front=3; focus_loss(); tick(); assert(asked==1 && !g_parked && g_live_disp);
    tick(); assert(g_live_user && !g_focus_left && !g_park_want && !g_parked && the_app.opened==1 && reclaims==1);
    ticks(50); assert(asked==1 && g_live_disp);
    /* answered, held, ...: four times within 30 s; the fifth is left to the CIC, AA comes back after the call */
    for (int i=2;i<=4;++i) { front=3; focus_loss(); ticks(2); assert(asked==i && g_live_user && !g_parked); ticks(20); }
    front=3; focus_loss(); ticks(30); assert(asked==4 && g_parked && !g_live_user);
    front=6; ticks(6); assert(g_live_user && !g_parked && g_live_disp);
    /* later it works again */
    fresh(); front=3; focus_loss(); ticks(2); assert(asked==1 && g_live_user);
    /* the application changes a little before the focus goes, or after it */
    fresh(); front=3; ticks(3); assert(!asked); focus_loss(); ticks(2); assert(asked==1 && g_live_user);
    fresh(); focus_loss(); tick(); assert(g_parked); front=3; ticks(2); assert(asked==1 && g_live_user && !g_parked && g_live_disp);
    /* the CIC does not follow: asked four times, hidden after 2.5 s, back after the call */
    fresh(); obeys=0; front=3; focus_loss(); ticks(24); assert(asked==3 && !g_parked); ticks(5); assert(g_parked && !g_live_user);
    ticks(300); assert(asked==4 && g_parked); front=6; ticks(6); assert(g_live_user && !g_parked);
    /* it follows late: the second request, with the picture still there; the last one, with AA hidden */
    fresh(); obeys=0; front=3; focus_loss(); ticks(5); obeys=1; ticks(8); assert(asked==2 && g_live_user && !g_parked && hides==0);
    fresh(); obeys=0; front=3; focus_loss(); ticks(40); assert(asked==3 && g_parked); obeys=1; ticks(30); assert(asked==4 && g_live_user && !g_parked && g_live_disp);
    /* the HMI was busy for 1.7 s after the request (car log 2027-01-02): asked again, AA not hidden */
    fresh(); obeys=0; front=3; focus_loss(); tick(); now_ms+=1700; obeys=1; ticks(2); assert(asked==2 && g_live_user && !g_parked);
    /* the application manager is not available: hidden at once */
    fresh(); ask_rc=-1; front=3; focus_loss(); tick(); assert(g_parked && asked==1); ticks(30); assert(asked==1);
    /* reverse / PDC always wins: before, right after and long after the change */
    fresh(); front=3; focus_loss(); obeys=0; tick(); front=11; ticks(3); assert(g_parked && g_cam_view && asked==1);
    front=3; ticks(60); assert(asked==1);
    fresh(); front=11; ticks(20); front=3; focus_loss(); ticks(40); assert(!asked);
    /* another application, Disconnect, OPTION, the phone's own screen, a hidden AA: not ours */
    fresh(); front=15; focus_loss(); ticks(3); front=3; ticks(30); assert(!asked && g_parked);
    fresh(); g_user_off=1; front=3; focus_loss(); ticks(30); assert(!asked);
    fresh(); projected=0; front=3; focus_loss(); ticks(30); assert(!asked);
    fresh(); g_live_user=0; g_park_want=1; ticks(3); assert(g_parked); front=3; ticks(30); assert(!asked);
    fresh(); obeys=0; front=3; focus_loss(); tick(); assert(asked==1 && !g_parked); g_focus_left=0; g_opt_page=2; tick(); assert(g_parked && !g_live_user);
    /* it rang for 12 s with Multimedia in front, then the telephone page; after more than a minute: opened by hand */
    fresh(); focus_loss(); ticks(125); assert(g_parked && !asked); front=3; ticks(3); assert(asked==1 && g_live_user && !g_parked);
    fresh(); focus_loss(); ticks(620); front=3; ticks(30); assert(!asked);
    /* the phone reports its calls (cicaa_call): a telephone page without a call is the user's, one with it is not */
    g_aa_call=phone_call;
    fresh(); front=3; focus_loss(); ticks(2); assert(asked==1);                    /* not reported yet: as before */
    calls_now=0; fresh(); front=3; focus_loss(); ticks(2); assert(asked==1);       /* "no call", but never one seen: not trusted */
    fresh(); calls_now=2; ticks(2); front=3; focus_loss(); ticks(2); assert(asked==1 && g_live_user);
    calls_now=0; fresh(); front=3; focus_loss(); ticks(60); assert(!asked && g_parked);
    fresh(); front=3; focus_loss(); ticks(4); assert(!asked); calls_now=2; ticks(2); assert(asked==1 && g_live_user);   /* the page was quicker */
    calls_now=0; fresh(); obeys=0; calls_now=2; front=3; focus_loss(); ticks(3); calls_now=0; ticks(60); assert(asked==1 && g_parked);   /* over meanwhile */
    /* it rings under a CIC message, for two minutes; answered: the telephone page; refused or missed: AA by itself */
    fresh(); calls_now=1; focus_loss(); ticks(1200); assert(g_parked && !asked); calls_now=2; ticks(3); front=3; ticks(3); assert(asked==1 && g_live_user && !g_parked);
    calls_now=0; fresh(); focus_loss(); ticks(5); calls_now=1; ticks(100); assert(g_parked); calls_now=0; ticks(7); assert(g_parked); ticks(5); assert(g_live_user && !g_parked && g_live_disp && !asked);
    fresh(); calls_now=1; focus_loss(); ticks(20); calls_now=2; ticks(25); assert(g_parked); ticks(10); assert(g_live_user && !g_parked && !asked);
    /* AA was left long before it rang: it stays away */
    calls_now=0; fresh(); focus_loss(); ticks(100); calls_now=1; ticks(50); calls_now=0; ticks(50); assert(g_parked && !g_live_user);
    g_aa_call=0;
    /* switched off */
    fresh(); switch_on=0; front=3; focus_loss(); tick(); assert(!asked && g_parked);
    /* also then AA comes back after a call that rang first */
    fresh(); focus_loss(); ticks(125); front=3; ticks(200); assert(g_parked && !asked); front=6; ticks(6); assert(g_live_user && !g_parked);
}
int main(){
    /* plain reverse: AA comes back, also when the main menu is the application before and after */
    reset(); run(11,8000); run(15,1000);
    assert(the_app.opened==1 && g_live_user && !g_park_want && hides==1);
    /* the car's loop: reopened, the view back at once, the menu again -> no second reopening */
    run(11,1000); run(15,1000);
    assert(the_app.opened==1 && !g_live_user && g_park_want && hides==1);
    run(11,1000); run(15,1000); assert(the_app.opened==1);
    /* MENU seen during the view: hidden at the first end */
    reset(); run(11,2000); g_cam_menu=1; run(15,1000);
    assert(!the_app.opened && !g_live_user && g_park_want && !hides);
    /* a second manoeuvre later is a normal one again */
    reset(); run(11,2000); run(15,5000); run(11,2000); run(15,1000);
    assert(the_app.opened==2 && g_live_user && !g_park_want);
    /* view back at once, but not the main menu after it: AA comes back */
    reset(); run(9,1000); run(11,2000); run(9,1000); run(11,1000); run(9,1000);
    assert(the_app.opened==2 && g_live_user);
    /* AA started under the view (the car's first start): its page again after it, whatever application follows */
    reset(); g_live_disp=0; run(11,1000); g_live_disp=1; aa_page_open(&the_app); assert(the_app.opened==1);
    run(11,1000); run(9,1000); assert(the_app.opened==2 && g_live_user && !g_park_want && hides==1);
    run(9,5000); assert(the_app.opened==2);
    /* MENU before AA was on screen does not hide it, MENU after it does */
    reset(); g_live_disp=0; run(11,1000); g_cam_menu=1; g_live_disp=1; aa_page_open(&the_app); run(15,1000);
    assert(the_app.opened==2 && g_live_user);
    reset(); g_live_disp=0; run(11,1000); g_live_disp=1; aa_page_open(&the_app); g_cam_menu=1; run(15,1000);
    assert(the_app.opened==1 && !g_live_user && g_park_want);
    /* no view: opened once */
    reset(); aa_page_open(&the_app); run(9,2000); assert(the_app.opened==1);
    /* issue 239: focus lost, telephone 7 s later, Multimedia again and no event -> AA back, after 1 s of it */
    lose(6); run(6,6900); run(3,19000); run(6,750); assert(!g_live_user); run(6,250); assert(g_live_user && !g_focus_left);
    /* the telephone comes right back over AA: not fought */
    run(6,1000); lose(6); run(3,3000); run(6,9000); assert(!g_live_user);
    /* a later call is a normal one again */
    g_live_user=1; g_focus_left=0; run(6,20000); lose(6); run(3,3000); run(6,2000); assert(g_live_user);
    /* MENU, another application in between, or the telephone long after AA was left: the user's */
    run(6,9000); lose(6); run(15,1000); run(6,5000); assert(!g_live_user);
    lose(6); run(3,3000); run(15,1000); run(6,5000); assert(!g_live_user);
    lose(6); run(6,62000); run(3,3000); run(6,5000); assert(!g_live_user);
    g_call_resume_ms=0; lose(6); run(6,12000); run(3,3000); run(6,5000); assert(g_live_user);      /* it rang first (car log 2027-01-02) */
    lose(15); run(15,12000); run(3,3000); run(6,5000); assert(!g_live_user);
    /* session gone during the call */
    lose(6); run(3,3000); g_aa_polling=0; run(6,1000); g_aa_polling=1; run(6,5000); assert(!g_live_user);
    /* reverse during the call */
    lose(6); run(3,5000); run(11,5000); run(3,2000); run(6,2000); assert(g_live_user);
    assert(!asked && !reclaims);                        /* "Calls: stay in AA" is off: nothing of it ran */
    calls();
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "cam.cpp"
    path.write_text(code)
    exe = path.with_suffix(".exe")
    subprocess.run(["g++", "-std=c++98", str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print("PASS camera guard: reverse, MENU during the view, bounced view, later view, other application, AA started under the view, phone call, calls stay in AA")
