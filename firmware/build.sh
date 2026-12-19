#!/bin/zsh
# usage: build.sh <sketch.ino> <out.hex> [libdir ...]   (manual build: Arduino15 toolchain is x86-only)
set -e
SK=$1; OUT=$2; shift 2; LIBS=("$@"); O=$(mktemp -d)
AVR=~/Library/Arduino15/packages/arduino/hardware/avr/1.8.7
CORE=$AVR/cores/arduino; VAR=$AVR/variants/leonardo
DEFS=(-mmcu=atmega32u4 -DF_CPU=16000000L -DARDUINO=10819 -DARDUINO_AVR_LEONARDO -DARDUINO_ARCH_AVR -DUSB_VID=0x2341 -DUSB_PID=0x8036 '-DUSB_MANUFACTURER="Unknown"' '-DUSB_PRODUCT="MidiController"')
INC=(-I$CORE -I$VAR); for L in $LIBS; do INC+=(-I$L); done; CF=(-Os -g -w -ffunction-sections -fdata-sections -flto)
{ echo '#include <Arduino.h>'; cat $SK; } > $O/sketch.cpp
for f in $CORE/*.c; do avr-gcc -c $CF -std=gnu11 $DEFS $INC $f -o $O/${f:t}.o; done
LIBSRC=(); for L in $LIBS; do LIBSRC+=($L/*.cpp(N)); done
for f in $CORE/*.cpp $LIBSRC $O/sketch.cpp; do avr-g++ -c $CF -std=gnu++11 -fpermissive -fno-exceptions -fno-threadsafe-statics $DEFS $INC $f -o $O/${f:t}.o; done
for f in $CORE/*.S; do avr-gcc -c -x assembler-with-cpp -flto $DEFS $INC $f -o $O/${f:t}.o; done
avr-gcc -w -Os -flto -fuse-linker-plugin -Wl,--gc-sections -mmcu=atmega32u4 -o $O/out.elf $O/*.o -lm
avr-objcopy -O ihex -R .eeprom $O/out.elf $OUT
avr-size $O/out.elf
