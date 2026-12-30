/* aawifi: see aw_sock.h. GPL-3.0-or-later. */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "lwip/api.h"
#include "lwip/priv/sockets_priv.h"
#include "lwip/sockets.h"

#include "aw_sock.h"

int aw_sock_listen(int port)
{
    struct sockaddr_in sa;
    int on = 1, fd = lwip_socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0)
        return -1;
    lwip_setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    memset(&sa, 0, sizeof(sa));
    sa.sin_len = sizeof(sa);
    sa.sin_family = AF_INET;
    sa.sin_port = lwip_htons((u16_t)port);
    sa.sin_addr.s_addr = 0; /* any: the access point's netif comes and goes with the dongle */
    if (lwip_bind(fd, (struct sockaddr *)&sa, sizeof(sa)) != 0 || lwip_listen(fd, 1) != 0) {
        lwip_close(fd);
        return -1;
    }
    return fd;
}

int aw_sock_accept(int lfd)
{
    struct sockaddr_in sa;
    socklen_t len = sizeof(sa);
    int on = 1, idle = 5, intvl = 2, cnt = 3, buf = 64 * 1024;
    int c = lwip_accept(lfd, (struct sockaddr *)&sa, &len);
    if (c < 0)
        return -1;
    lwip_setsockopt(c, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));
    lwip_setsockopt(c, SOL_SOCKET, SO_KEEPALIVE, &on, sizeof(on));
    lwip_setsockopt(c, IPPROTO_TCP, TCP_KEEPIDLE, &idle, sizeof(idle));
    lwip_setsockopt(c, IPPROTO_TCP, TCP_KEEPINTVL, &intvl, sizeof(intvl));
    lwip_setsockopt(c, IPPROTO_TCP, TCP_KEEPCNT, &cnt, sizeof(cnt));
    lwip_setsockopt(c, SOL_SOCKET, SO_RCVBUF, &buf, sizeof(buf));
    return c;
}

static int rcvtimeo_set(int fd, int timeout_ms)
{
    struct lwip_sock *sock = lwip_socket_dbg_get_socket(fd);
    if (!sock || !sock->conn)
        return -1;
    netconn_set_recvtimeout(sock->conn, (u32_t)timeout_ms);
    return 0;
}

int aw_sock_recv(int fd, void *buf, size_t max, int timeout_ms)
{
    int n;
    if (timeout_ms <= 0) {
        n = (int)lwip_recv(fd, buf, max, MSG_DONTWAIT);
    } else {
        if (rcvtimeo_set(fd, timeout_ms) != 0)
            return -2;
        n = (int)lwip_recv(fd, buf, max, 0);
    }
    if (n > 0)
        return n;
    if (n == 0)
        return -1;
    return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR ? 0 : -2;
}

int aw_sock_send_all(int fd, const void *buf, size_t len)
{
    const char *p = buf;
    while (len > 0) {
        int n = (int)lwip_send(fd, p, len, 0);
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0)
            return -1;
        p += n;
        len -= (size_t)n;
    }
    return 0;
}

void aw_sock_close(int fd) { lwip_close(fd); }
