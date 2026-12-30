/* aawifi: the ctype functions that lwIP/mbed TLS call, here instead of from the car's libc (the stand-in headers make
 * them calls; QNX's own headers use macros, so no car-tested program imports them). ASCII only, as "C" locale. */
#ifdef AW_OPEN_HEADERS
int isdigit(int c) { return c >= '0' && c <= '9'; }
int islower(int c) { return c >= 'a' && c <= 'z'; }
int isspace(int c) { return c == ' ' || (c >= '\t' && c <= '\r'); }
int isxdigit(int c) { return isdigit(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'); }
#else
typedef int aw_libc_empty; /* QNX's <ctype.h> has them */
#endif
