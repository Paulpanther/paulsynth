// MidiController firmware: USB MIDI + USB serial (composite).
// 4x3 key matrix -> Note On/Off. Open+close the serial port at 1200 baud to jump to the DFU bootloader.
#include <avr/io.h>
#include <avr/wdt.h>
#include <util/delay.h>
#include <MIDIUSB.h>

__attribute__((naked, used, section(".init3"))) void early_init(void) {
  CLKPR = _BV(CLKPCE);  // factory CKDIV8 -> run at full 16 MHz
  CLKPR = 0;
  MCUSR = 0;            // watchdog may still run after a WDT reset (dfu launch)
  WDTCSR = _BV(WDCE) | _BV(WDE);
  WDTCSR = 0;
}

// ---- configuration ----
static const uint8_t OCTAVE_BASE = 48;   // C3 = 48 (Roland/spec naming)
static const uint8_t MIDI_CHANNEL = 0;   // 0 = channel 1
static const uint8_t VELOCITY = 100;
static const uint8_t DEBOUNCE_MS = 5;

struct Pin { volatile uint8_t *ddr, *port, *pin; uint8_t bit; };
static const Pin ROWS[4] = {
  {&DDRF, &PORTF, &PINF, 0},  // row0 PF0 (U1 pin 41)
  {&DDRF, &PORTF, &PINF, 1},  // row1 PF1 (pin 40)
  {&DDRB, &PORTB, &PINB, 4},  // row2 PB4 (pin 28)
  {&DDRB, &PORTB, &PINB, 5},  // row3 PB5 (pin 29)
};
static const Pin COLS[3] = {
  {&DDRB, &PORTB, &PINB, 6},  // col0 PB6 (pin 30)
  {&DDRC, &PORTC, &PINC, 6},  // col1 PC6 (pin 31)
  {&DDRC, &PORTC, &PINC, 7},  // col2 PC7 (pin 32)
};
// key index = row*3 + col (K1..K12 left to right); note = OCTAVE_BASE + index
static const char *NAMES[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};

static bool stable[12];
static uint8_t cnt[12];

static void rowRelease(uint8_t r) { *ROWS[r].ddr &= ~_BV(ROWS[r].bit); *ROWS[r].port &= ~_BV(ROWS[r].bit); }
static void rowDrive(uint8_t r)   { *ROWS[r].port &= ~_BV(ROWS[r].bit); *ROWS[r].ddr |= _BV(ROWS[r].bit); }

static void sendNote(bool on, uint8_t note) {
  midiEventPacket_t p = { (uint8_t)(on ? 0x09 : 0x08), (uint8_t)((on ? 0x90 : 0x80) | MIDI_CHANNEL), note, (uint8_t)(on ? VELOCITY : 0) };
  MidiUSB.sendMIDI(p);
  MidiUSB.flush();
}

static void logKey(bool down, uint8_t k) {
  if (!Serial.dtr()) return;   // no terminal open (Serial's bool operator would delay 10 ms)
  Serial.print(down ? "DOWN " : "UP "); Serial.print(NAMES[k]);
  Serial.print(" (r"); Serial.print(k / 3); Serial.print(",c"); Serial.print(k % 3);
  Serial.print(") note "); Serial.println(OCTAVE_BASE + k);
}

static void printState() {
  Serial.print("STATE");
  for (uint8_t k = 0; k < 12; k++) { Serial.print(' '); Serial.print(NAMES[k]); Serial.print('='); Serial.print(stable[k] ? '1' : '0'); }
  Serial.println();
}

// Host opened the port at 1200 baud and dropped DTR: leave USB and enter the Atmel DFU bootloader.
static void jumpToBootloader() {
  cli();
  wdt_reset(); MCUSR = 0;
  WDTCSR = _BV(WDCE) | _BV(WDE); WDTCSR = 0;   // cancel the CDC core's watchdog reset
  for (uint8_t r = 0; r < 4; r++) rowRelease(r);
  UDIEN = 0; UEIENX = 0;
  UDCON |= _BV(DETACH);          // disconnect from the host
  USBCON = _BV(FRZCLK);          // USB controller off, clock frozen
  PLLCSR = 0;
  TIMSK0 = 0; TCCR0B = 0;        // stop the millis() timer
  for (uint16_t i = 0; i < 250; i++) _delay_ms(1);  // let the host notice the disconnect
  ((void (*)(void))0x3800)();     // DFU bootloader, byte address 0x7000
  for (;;);
}

void setup() {
  for (uint8_t r = 0; r < 4; r++) rowRelease(r);
  for (uint8_t c = 0; c < 3; c++) { *COLS[c].ddr &= ~_BV(COLS[c].bit); *COLS[c].port |= _BV(COLS[c].bit); }
  Serial.begin(115200);
}

void loop() {
  static unsigned long last = 0;

  if (Serial.baud() == 1200 && !Serial.dtr()) jumpToBootloader();
  while (Serial.available()) { if (Serial.read() == '?') printState(); }
  while (MidiUSB.read().header != 0) {}   // discard incoming MIDI

  unsigned long now = micros();
  if (now - last < 1000) return;   // ~1 kHz scan
  last = now;
  for (uint8_t r = 0; r < 4; r++) {
    rowDrive(r);
    delayMicroseconds(5);
    for (uint8_t c = 0; c < 3; c++) {
      uint8_t k = r * 3 + c;
      bool raw = !(*COLS[c].pin & _BV(COLS[c].bit));
      if (raw == stable[k]) { cnt[k] = 0; continue; }
      if (++cnt[k] >= DEBOUNCE_MS) {
        stable[k] = raw; cnt[k] = 0;
        sendNote(raw, OCTAVE_BASE + k);
        logKey(raw, k);
      }
    }
    rowRelease(r);
  }
}
