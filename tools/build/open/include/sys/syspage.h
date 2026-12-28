/* The system page's layout is not described here. Its only use is the clock rate of a log line (aa_usb_qnx.c,
 * read_cost): rate 0 makes it log 0 ns. */
#include "qnx_abi.h"
#define SYSPAGE_ENTRY(e) (&_open_syspage_##e)
static const struct { uint64_t cycles_per_sec; } _open_syspage_qtime = {0};
