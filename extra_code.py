import time
from sol_reader import open_solitaire, open_process, read_uint32, read_uint8, CloseHandle

# Static pointer to the heap GameState region
GAME_STATE_PTR_ADDR = 0x100D01C

# Adjust this to your Solitaire executable
EXE_PATH = r"C:\Users\amlew\OneDrive\Documents\My Files\School\CompSec\CompSecT2\sol.exe"

# Scan range and step for offsets
SCAN_START = 0x50
SCAN_END   = 0xA0
STEP       = 4

if __name__ == '__main__':
    # 1) Launch Solitaire
    proc = open_solitaire(EXE_PATH)
    time.sleep(5)
    h = open_process(proc.pid)

    try:
        # 2) Read the base heap pointer
        state_ptr = read_uint32(h, GAME_STATE_PTR_ADDR)
        print(f"state_ptr = 0x{state_ptr:08X}")
        print("Scanning for pile pointers:")

        # 3) Iterate possible offsets
        for delta in range(SCAN_START, SCAN_END + 1, STEP):
            addr = state_ptr + delta
            try:
                ptr = read_uint32(h, addr)
                cnt = read_uint8(h, ptr + 0x1C)
            except Exception:
                continue
            # Filter for plausible pile counts (0–13)
            if 0 <= cnt <= 13:
                print(f"  offset=0x{delta:02X} -> ptr=0x{ptr:08X}, count={cnt}")

    finally:
        # 4) Clean up handles and process
        CloseHandle(h)
        proc.kill()

###################### DEBUG FUNCTIONS ##########################

def print_all_tableau_cards(tableau):
    '''Print all cards (face-up and face-down) in each tableau column.'''
    for idx, col in enumerate(tableau):
        cards = []
        for (face, suit, is_up) in col:
            status = 'U' if is_up else 'D'
            # Decode face and suit
            if 0 <= face < len(faces) and 0 <= suit < len(suits):
                face_str = faces[face]
                suit_str = suits[suit]
                card_str = f"{face_str} of {suit_str} ({status})"
            else:
                card_str = f"InvalidCard(face={face}, suit={suit}, status={status})"
            cards.append(card_str)
        line = ', '.join(cards) if cards else '(empty)'
        print(f"Tableau {idx}: {line}")
        
def print_all_stock_cards(stock):
    '''Print all cards (face-up and face-down) in the stock pile.'''
    cards = []
    for (face, suit, is_up) in stock:
        status = 'U' if is_up else 'D'
        if 0 <= face < len(faces) and 0 <= suit < len(suits):
            cards.append(f"{faces[face]} of {suits[suit]} ({status})")
        else:
            cards.append(f"InvalidCard(face={face}, suit={suit})")
    print(f"Stock: {', '.join(cards) or '(empty)'}")
    
###################### END DEBUG FUNCTIONS ##########################