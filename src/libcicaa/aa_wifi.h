#ifndef AA_WIFI_H
#define AA_WIFI_H
#include "aa_core.h"
/* Wireless Android Auto: the phone's TCP connection, held by the separate program aawifi (third_party/aawifi). */
#define AA_USB_WIFI (-6)               /* aa_usb_open: no phone on the cable, but one is waiting on Wi-Fi */
#define AA_WIFI_START_S 150            /* Connect waits this much longer, at most, while the stick is starting */
#define AA_WIFI_TOKEN 0x40000000       /* bit of cicaa_watch()'s token: the phone is on Wi-Fi, not on USB */
int aa_wifi_on(void);                  /* the switch: aawifi.on exists */
int aa_wifi_token(void);               /* AA_WIFI_TOKEN | connection number while a phone waits, else 0. Never blocks. */
int aa_wifi_starting(void);            /* 1: aawifi has found the stick and is still starting it. Never blocks. */
int aa_wifi_open(aa_log_fn lg, aa_transport_t *t);   /* 0: *t is the phone's connection; -1 */
void aa_wifi_close(void);
#endif
