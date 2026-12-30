/* aawifi with the open toolchain only: what ../include lacks for it, force-included by build.py. As there: own
 * declarations; the functions are imported by the aawifi 0.2 that ran in a car, unless noted. Not used with Momentics. */
#ifndef AW_EXTRA_H
#define AW_EXTRA_H
#include <qnx_abi.h>
#include <sys/usbdi.h>
#define FD_SETSIZE 256
#define FD_CLR(n, s) ((s)->fds_bits[(unsigned)(n) / 32] &= ~(1u << ((unsigned)(n) % 32)))
#define FD_ISSET(n, s) (((s)->fds_bits[(unsigned)(n) / 32] >> ((unsigned)(n) % 32)) & 1u)
#define EADDRNOTAVAIL 49
#define ENOSPC 28
#define ENODEV 19
#define ENOTTY 25
#define ENOSYS 89
#define EWOULDBLOCK EAGAIN
#define EBADF 9
#define ENOBUFS 55
#define ENOTCONN 57
#define EALREADY 37
#define EINPROGRESS 36
#define EADDRINUSE 48
#define EHOSTUNREACH 65
#define EISCONN 56
#define ECONNABORTED 53
#define ECONNRESET 54
#define ENOPROTOOPT 42
#define EDOM 33
#define ENFILE 23
#define ENETDOWN 50
#define EMSGSIZE 40
#define EOPNOTSUPP 45
#define EAFNOSUPPORT 47
#define EDESTADDRREQ 39
#define EFAULT 14
#define USB_ATTRIB_INTERRUPT 3
int usbd_setup_interrupt(struct usbd_urb *, _uint32, void *, _uint32);
int fseek(FILE *, long, int);
long ftell(FILE *);
int remove(const char *);
int fstat(int, struct stat *);
int strcasecmp(const char *, const char *);
int strncasecmp(const char *, const char *, size_t);
int pthread_attr_destroy(pthread_attr_t *);
int pthread_equal(pthread_t, pthread_t);
typedef int pthread_key_t;
int pthread_key_create(pthread_key_t *, void (*)(void *));
void *pthread_getspecific(pthread_key_t);
int pthread_setspecific(pthread_key_t, const void *);
typedef struct { int once; pthread_mutex_t m; } pthread_once_t;
#define PTHREAD_ONCE_INIT {0, PTHREAD_MUTEX_INITIALIZER}
int pthread_once(pthread_once_t *, void (*)(void));
int pthread_mutex_destroy(pthread_mutex_t *);
typedef struct { uint32_t _opaque[16]; } aw_mutexattr_t;
#define pthread_mutexattr_t aw_mutexattr_t
int pthread_mutexattr_init(pthread_mutexattr_t *);
int pthread_mutexattr_destroy(pthread_mutexattr_t *);
int pthread_mutexattr_settype(pthread_mutexattr_t *, int);
#define PTHREAD_MUTEX_RECURSIVE 1
/* lwIP's threads: aawifi sends no signals, so blocking them is left out here */
#define SIG_SETMASK 2
#define pthread_sigmask(how, set, old) ((void)(set), (void)(old), 0)
int ChannelCreate(unsigned);
int MsgReceive(int, void *, int, void *);
int MsgReply(int, int, const void *, int);
int MsgError(int, int);
#endif
