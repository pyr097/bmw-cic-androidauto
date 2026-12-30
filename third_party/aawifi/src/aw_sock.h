/* aawifi: the few lwIP socket calls aw_main.c needs. Apart from it, because lwip/sockets.h and QNX's own headers
 * (sys/neutrino.h, unistd.h) both define struct iovec and friends. GPL-3.0-or-later, as aw_main.c. */
#ifndef AW_SOCK_H
#define AW_SOCK_H
#include <stddef.h>

int aw_sock_listen(int port);              /* any address; -1 */
int aw_sock_accept(int lfd);               /* one connection, its options set; -1 */
/* > 0 bytes; 0: nothing within timeout_ms (0: does not wait); -1: the phone ended it; -2: failed */
int aw_sock_recv(int fd, void *buf, size_t max, int timeout_ms);
int aw_sock_send_all(int fd, const void *buf, size_t len);   /* 0, -1 */
void aw_sock_close(int fd);
#endif
