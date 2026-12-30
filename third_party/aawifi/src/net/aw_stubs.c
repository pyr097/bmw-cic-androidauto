/*
 * aawifi: cp_wireless.c (bmw-cic-mmi, GPL-3.0) announces AirPlay over mDNS and asks the iPhone to start CarPlay
 * (cp_mdns.c, cp_ctrl.c). Android Auto needs neither: the phone gets the access point and our TCP port over Bluetooth.
 * These stand-ins keep cp_wireless.c as it is.
 */
#include <stddef.h>
#include <stdint.h>

#include "cp_ctrl.h"
#include "cp_mdns.h"

static int g_dummy;

struct cp_mdns *cp_mdns_start(struct netif *netif, const struct cp_mdns_cfg *cfg)
{
    (void)netif;
    (void)cfg;
    return (struct cp_mdns *)(void *)&g_dummy;
}
void cp_mdns_announce(struct cp_mdns *m) { (void)m; }
void cp_mdns_browse_ctrl(struct cp_mdns *m) { (void)m; }
void cp_mdns_stop(struct cp_mdns *m) { (void)m; }

struct cp_ctrl *cp_ctrl_start(const struct cp_ctrl_cfg *cfg)
{
    (void)cfg;
    return (struct cp_ctrl *)(void *)&g_dummy;
}
void cp_ctrl_stop(struct cp_ctrl *c) { (void)c; }
void cp_ctrl_joined(struct cp_ctrl *c) { (void)c; }
void cp_ctrl_left(struct cp_ctrl *c) { (void)c; }
void cp_ctrl_found(struct cp_ctrl *c, const struct cp_mdns_ctrl *ctrl)
{
    (void)c;
    (void)ctrl;
}
