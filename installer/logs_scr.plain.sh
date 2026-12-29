#!/bin/ksh
# AAPlugin LOG EXPORT for the BMW CIC HIGH. Runs from the USB stick like the
# installer (/fs/usb0/copie_scr.sh, encoded). Only acts when the stick has the
# AALOGEXPORT folder. Copies the logs to AALOGS/<n>/ on the stick. Nothing on the
# CIC is changed or deleted, and there is no reboot. Report: AAEXPORT.TXT
PATH=/bin:/usr/bin:/sbin:/usr/sbin:/opt/bin:/mnt/EFS_RO/opt/bin:/mnt/EFS_RO/bin:/proc/boot
export PATH
USB=/fs/usb0
for C in "${0%/*}" /fs/usb0 /fs/usb1 /fs/usb2 /mnt/usb0 /mnt/usb1 /fs/umass0 /fs/umass1 /mnt/umass0 /mnt/umass1 /mnt/umass*; do
 [ -d "$C/AALOGEXPORT" ] && { USB=$C; break; }
done
[ -d "$USB/AALOGEXPORT" ] || exit 0
LOG="$USB/AAEXPORT.TXT"
DIR=/mnt/hbdebug/aap
echo "AAPlugin log export @VERSION@" > "$LOG" || exit 80
exec >> "$LOG" 2>&1
flush() { /bin/sync 2>/dev/null; sync 2>/dev/null; }
trap 'flush' EXIT
date 2>/dev/null

I=0
while [ ! -d /mnt/hbdebug ] && [ "$I" -lt 60 ]; do
 [ "$I" = 0 ] && echo "HDD_WAIT up to 60 s"
 sleep 1; I=$((I+1))
done

COUNT=0; FAIL=0; SET=
for F in "$DIR"/logs/*; do
 [ -f "$F" ] || continue
 if [ -z "$SET" ]; then
  [ -d "$USB/AALOGS" ] || mkdir "$USB/AALOGS"
  N=1
  while [ "$N" -le 99 ]; do
   if mkdir "$USB/AALOGS/$N" 2>/dev/null; then SET="$USB/AALOGS/$N"; break; fi
   N=$((N+1))
  done
  [ -n "$SET" ] || { echo "EXPORT_FAILED cannot create AALOGS folder"; exit 0; }
  echo "LOGS -> AALOGS/$N"
  [ -s /dev/shmem/aap.loaded ] && cp /dev/shmem/aap.loaded "$SET/VERSIONS.TXT"
 fi
 if cp "$F" "$SET/${F##*/}"; then COUNT=$((COUNT+1)); echo "LOG_COPIED ${F##*/}"
 else FAIL=1; echo "LOG_FAILED ${F##*/} (stick full?)"; fi
done
flush
if [ "$FAIL" = 1 ]; then echo "EXPORT_INCOMPLETE"
elif [ "$COUNT" = 0 ]; then echo "NO_LOGS_ON_CIC (was Logging on?)"
else echo "EXPORT_OK files=$COUNT"; fi
exit 0
