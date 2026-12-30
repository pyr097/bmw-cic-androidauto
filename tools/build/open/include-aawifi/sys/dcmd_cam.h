/* The CAM pass-through devctl (sys/dcmd_cam.h). NOT CHECKED against Momentics: good for compiling and for the tests on
 * a PC. A stick for a car whose Wi-Fi stick starts as a CD-ROM is to be built with Momentics. */
#ifndef AW_DCMD_CAM_H
#define AW_DCMD_CAM_H
#include <aw_extra.h>
#define CAM_DIR_NONE 0xc0u
#define CAM_AUTOSNS_VALID 0x80u
typedef struct {
    _uint32 cam_status, cam_flags;
    _uint8 cam_cdb_len, cam_scsi_status, cam_sense_len, cam_resid;
    _uint32 cam_timeout, cam_dxfer_len, cam_data_ptr, cam_sense_ptr;
    _uint8 cam_cdb[16];
} CAM_PASS_THRU;
#define DCMD_CAM_PASS_THRU __DIOTF(0x0c, 1, CAM_PASS_THRU)
#endif
