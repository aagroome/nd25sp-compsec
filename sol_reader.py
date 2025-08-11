import subprocess
import time
import ctypes
import struct
from ctypes import wintypes

# WinAPI constants
PROCESS_VM_READ           = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400

# Static game-state pointer address
GAME_STATE_PTR_ADDR = 0x100D01C

# Offsets (from state_ptr) to each of the 13 pile pointers
PILE_POINTER_OFFSETS = [
    0x6C,  # STOCK (24 cards)
    0x70,  # WASTE (starts empty)
    0x74,  # FOUNDATION 0
    0x78,  # FOUNDATION 1
    0x7C,  # FOUNDATION 2
    0x80,  # FOUNDATION 3
    0x84,  # TABLEAU 0 (1 card)
    0x88,  # TABLEAU 1 (2 cards)
    0x8C,  # TABLEAU 2 (3 cards)
    0x90,  # TABLEAU 3 (4 cards)
    0x94,  # TABLEAU 4 (5 cards)
    0x98,  # TABLEAU 5 (6 cards)
    0x9C,  # TABLEAU 6 (7 cards)
]
NUM_PILES = len(PILE_POINTER_OFFSETS)

# Load kernel32 functions
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
OpenProcess       = k32.OpenProcess
ReadProcessMemory = k32.ReadProcessMemory
CloseHandle       = k32.CloseHandle

OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
OpenProcess.restype  = wintypes.HANDLE

ReadProcessMemory.argtypes = [
    wintypes.HANDLE,
    wintypes.LPCVOID,
    wintypes.LPVOID,
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t)
]
ReadProcessMemory.restype = wintypes.BOOL

CloseHandle.argtypes = [wintypes.HANDLE]
CloseHandle.restype  = wintypes.BOOL


def open_solitaire(exe_path):
    '''Launch Solitaire and return the process handle.'''
    return subprocess.Popen([exe_path], shell=False)


def open_process(pid):
    '''Open a handle to the target process for reading.'''
    h = OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
    if not h:
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def read_memory(h_proc, addr, size):
    '''Read `size` bytes from `addr` in process `h_proc`.'''
    buf = ctypes.create_string_buffer(size)
    n   = ctypes.c_size_t()
    if not ReadProcessMemory(h_proc, addr, buf, size, ctypes.byref(n)):
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.raw[:n.value]


def read_uint32(h_proc, addr):
    data = read_memory(h_proc, addr, 4)
    return struct.unpack('<I', data)[0]


def read_uint8(h_proc, addr):
    data = read_memory(h_proc, addr, 1)
    return struct.unpack('<B', data)[0]

def run_solitaire(exe_path):
    proc   = open_solitaire(exe_path)
    pid    = proc.pid
    time.sleep(2.5)                     # Sol needs time to init

    return pid

def read_game_state(pid):
    '''
    Launch Solitaire, attach, and read all 13 piles dynamically.
    Returns a dict with keys: 'stock', 'waste', 'foundations', 'tableau'.
    Each entry is a list of cards as tuples (face, suit, face_up).
    '''
    h_proc = open_process(pid)

    try:
        # Read base pointer to heap region
        state_ptr = read_uint32(h_proc, GAME_STATE_PTR_ADDR)
        # Read each pile pointer at its offset
        pile_ptrs = [ read_uint32(h_proc, state_ptr + off) for off in PILE_POINTER_OFFSETS ]

        stock = []
        waste = []
        foundations = []
        tableau = []

        for idx, P in enumerate(pile_ptrs):
            count = read_uint8(h_proc, P + 0x1C)
            cards = []
            for j in range(count):
                addr      = P + 0x24 + j * 12
                raw       = read_uint32(h_proc, addr)
                code      = raw & 0xFF
                flag_byte = (raw >> 8) & 0xFF
                face_up   = bool(flag_byte & 0x80)
                face      = code // 4
                suit      = code % 4
                cards.append((face, suit, face_up))

            if   idx == 0:
                stock = cards
            elif idx == 1:
                waste = cards
            elif 2 <= idx <= 5:
                foundations.append(cards)
            else:
                tableau.append(cards)

        return {
            'stock':       stock,
            'waste':       waste,
            'foundations': foundations,
            'tableau':     tableau,
        }
    finally:
        CloseHandle(h_proc)
