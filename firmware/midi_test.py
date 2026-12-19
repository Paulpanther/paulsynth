#!/usr/bin/env python3
"""MIDI test for the MidiController board via macOS CoreMIDI (ctypes, stdlib only).
Asks for key presses and checks Note On / Note Off. Usage: python3 midi_test.py [C D ...]"""
import ctypes, ctypes.util, queue, sys, time

NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
BASE = 48   # C3 = 48
TIMEOUT = 120.0

cm = ctypes.cdll.LoadLibrary(ctypes.util.find_library('CoreMIDI'))
cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library('CoreFoundation'))
u32, vp = ctypes.c_uint32, ctypes.c_void_p
cf.CFStringCreateWithCString.restype = vp; cf.CFStringCreateWithCString.argtypes = [vp, ctypes.c_char_p, u32]
cf.CFStringGetCString.argtypes = [vp, ctypes.c_char_p, ctypes.c_long, u32]
cm.MIDIGetNumberOfSources.restype = ctypes.c_ulong
cm.MIDIGetSource.restype = u32; cm.MIDIGetSource.argtypes = [ctypes.c_ulong]
cm.MIDIObjectGetStringProperty.argtypes = [u32, vp, ctypes.POINTER(vp)]
cm.MIDIClientCreate.argtypes = [vp, vp, vp, ctypes.POINTER(u32)]
READPROC = ctypes.CFUNCTYPE(None, vp, vp, vp)
cm.MIDIInputPortCreate.argtypes = [u32, vp, READPROC, vp, ctypes.POINTER(u32)]
cm.MIDIPortConnectSource.argtypes = [u32, u32, vp]
UTF8 = 0x08000100
cfs = lambda s: cf.CFStringCreateWithCString(None, s.encode(), UTF8)
kName = vp.in_dll(cm, 'kMIDIPropertyName')

def name_of(obj):
    out = vp()
    if cm.MIDIObjectGetStringProperty(obj, kName, ctypes.byref(out)) != 0: return '?'
    buf = ctypes.create_string_buffer(256); cf.CFStringGetCString(out, buf, 256, UTF8)
    return buf.value.decode()

events = queue.Queue()

@READPROC
def on_read(pktlist, refcon, srcref):
    base = pktlist
    n = ctypes.c_uint32.from_address(base).value
    p = base + 4
    for _ in range(n):
        length = ctypes.c_uint16.from_address(p + 8).value
        data = ctypes.string_at(p + 10, length)
        events.put(bytes(data))
        p = (p + 10 + length + 3) & ~3   # MIDIPacketNext on arm64 (4-byte aligned)

def main():
    keys = sys.argv[1:] or ['C', 'D']
    srcs = [(cm.MIDIGetSource(i), name_of(cm.MIDIGetSource(i))) for i in range(cm.MIDIGetNumberOfSources())]
    print('MIDI sources:', [n for _, n in srcs] or 'none')
    mine = [s for s in srcs if 'midicontroller' in s[1].lower()]
    if not mine:
        sys.exit('FAIL: no MIDI source named MidiController')
    client, port = u32(), u32()
    assert cm.MIDIClientCreate(cfs('midi_test'), None, None, ctypes.byref(client)) == 0
    assert cm.MIDIInputPortCreate(client, cfs('in'), on_read, None, ctypes.byref(port)) == 0
    assert cm.MIDIPortConnectSource(port, mine[0][0], None) == 0
    print('listening on', mine[0][1])
    results = {}
    for k in keys:
        note = BASE + NAMES.index(k)
        print(f'\n>>> press and release {k} (expect note {note}, within {TIMEOUT:.0f} s)')
        got_on = got_off = False; end = time.time() + TIMEOUT
        while time.time() < end and not got_off:
            try: msg = events.get(timeout=0.2)
            except queue.Empty: continue
            i = 0
            while i + 2 < len(msg) + 0 and i < len(msg):
                st = msg[i]
                if st & 0xF0 in (0x80, 0x90) and i + 2 < len(msg):
                    n, v = msg[i+1], msg[i+2]; on = (st & 0xF0) == 0x90 and v > 0
                    print(f'   < {"NOTE ON " if on else "NOTE OFF"} ch{(st & 0x0F)+1} note {n} vel {v}')
                    if n == note and on: got_on = True
                    if n == note and not on and got_on: got_off = True
                    i += 3
                else:
                    i += 1
        results[k] = got_on and got_off
        print(f'{k}: {"PASS" if results[k] else "FAIL"}' + ('' if got_on else ' (no Note On)') + ('' if not got_on or got_off else ' (no Note Off)'))
    print('\nRESULT:', ' '.join(f'{k}={"PASS" if v else "FAIL"}' for k, v in results.items()))
    sys.exit(0 if all(results.values()) else 1)

if __name__ == '__main__':
    main()
