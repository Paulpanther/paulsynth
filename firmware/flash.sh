#!/bin/zsh
# usage: flash.sh <file.hex>
# Asks the running firmware to jump into the DFU bootloader (1200-baud touch on the serial port),
# then erases, flashes and launches. If the board doesn't enter DFU, press SW1 (script keeps waiting).
HEX=${1:?usage: flash.sh <file.hex>}
[[ -f $HEX ]] || { echo "no such file: $HEX"; exit 1; }
dfu() { ioreg -p IOUSB -w0 | grep -q ATm32U4DFU; }
if ! dfu; then
  PORTS=(/dev/cu.usbmodem*(N)); PORT=${PORTS[1]}
  if [[ -n $PORT ]]; then
    echo "1200-baud touch on $PORT"
    python3 - "$PORT" <<'PY'
import os, sys, termios, fcntl, struct
fd = os.open(sys.argv[1], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
a = termios.tcgetattr(fd); a[4] = a[5] = termios.B1200; a[2] |= termios.HUPCL
termios.tcsetattr(fd, termios.TCSANOW, a)
fcntl.ioctl(fd, 0x8004746c, struct.pack('I', 0x002))   # TIOCMBIS: DTR on
fcntl.ioctl(fd, 0x8004746b, struct.pack('I', 0x002))   # TIOCMBIC: DTR off -> bootloader jump
os.close(fd)
PY
  else
    echo "no serial port found"
  fi
fi
for i in $(seq 1 20); do dfu && break; sleep 0.5; done
if ! dfu; then
  echo "board did not enter DFU by itself: press SW1 now (waiting up to 5 min)"
  for i in $(seq 1 300); do dfu && break; sleep 1; done
  dfu || { echo "TIMEOUT: no DFU device"; exit 1; }
fi
echo "DFU device found"
dfu-programmer atmega32u4 erase --force 2>&1 || exit 2
dfu-programmer atmega32u4 flash "$HEX" 2>&1 || exit 3
perl -e 'alarm 10; exec @ARGV' dfu-programmer atmega32u4 launch --no-reset; echo "launch rc=$? (142 = timed out, usually still fine)"
for i in $(seq 1 20); do PORTS=(/dev/cu.usbmodem*(N)); (( ${#PORTS} )) && { echo "running: ${PORTS[1]}"; exit 0; }; sleep 0.5; done
echo "no serial port after launch"; exit 4
