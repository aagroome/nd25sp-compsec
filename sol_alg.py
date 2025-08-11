import heapq
import sol_reader
import copy
import sys

MAX_ITERS = 1 * (10**7)

suits = ['Clubs', 'Diamonds', 'Hearts', 'Spades']
faces = ['A','2','3','4','5','6','7','8','9','10','J','Q','K']

class SolitaireState:
    '''Immutable representation of a Solitaire position.'''
    __slots__ = ('stock', 'waste', 'foundations', 'tableau', '_h')

    def __init__(self, data):
        self.stock       = tuple(data['stock'])
        self.waste       = tuple(data['waste'])
        self.foundations = tuple(tuple(f) for f in data['foundations'])
        self.tableau     = tuple(tuple(col) for col in data['tableau'])

        self._h = self._compute_heuristic()

    def _compute_heuristic(self) -> float:
        # Buried face-down cards (hard to access)
        buried = sum(1 for col in self.tableau for (_f,_s,is_up) in col if not is_up)
        # Remaining cards not on foundations
        in_found = sum(len(f) for f in self.foundations)
        remaining = 52 - in_found

        return 2 * buried + remaining

        # Count of face-up moves currently ready to go to a foundation
        ready = 0
        if self.waste:
            f, s, _ = self.waste[-1]
            if len(self.foundations[s]) == f:
                ready += 1
        for col in self.tableau:
            if col:
                f, s, up = col[-1]
                if up and len(self.foundations[s]) == f:
                    ready += 1
        # Count of empty tableau columns (valuable space)
        empty_cols = sum(1 for col in self.tableau if not col)
        # Blocking factor: non-ready cards
        blocking = remaining - ready

        # Reward ready and empty columns
        h = 3.0 * buried + 0.7 * remaining + 1.5 * blocking - 2.0 * ready - 0.5 * empty_cols
        return h

    def is_goal(self):
        return all(len(f) == 13 for f in self.foundations)

    def _flip_stock_to_waste(self):
        if not self.stock:
            return []
        card = self.stock[-1]
        new_stock = self.stock[:-1]
        new_waste = self.waste + (card,)
        new_state = SolitaireState({
            'stock': new_stock,
            'waste': new_waste,
            'foundations': [list(f) for f in self.foundations],
            'tableau': [list(col) for col in self.tableau]
        })
        return [(new_state, 'Flip stock to waste', 1)]

    def _recycle_waste_to_stock(self):
        if self.stock:
            return []
        new_stock = self.waste[::-1]
        new_waste = ()
        new_state = SolitaireState({
            'stock': new_stock,
            'waste': new_waste,
            'foundations': [list(f) for f in self.foundations],
            'tableau': [list(col) for col in self.tableau]
        })
        return [(new_state, 'Recycle waste to stock', 1)]

    def _waste_to_foundation(self):
        if not self.waste:
            return []
        face, suit, is_up = self.waste[-1]
        pile = list(self.foundations[suit])
        # Foundation count must equal face value
        if len(pile) != face:
            return []
        new_stock = self.stock
        new_waste = self.waste[:-1]
        new_found = [list(f) for f in self.foundations]
        new_found[suit].append((face, suit, True))
        new_tab = [list(col) for col in self.tableau]
        new_state = SolitaireState({
            'stock': new_stock,
            'waste': new_waste,
            'foundations': new_found,
            'tableau': new_tab
        })
        desc = f"Move {faces[face]} of {suits[suit]} from waste to foundation {suit}"
        return [(new_state, desc, 1)]

    def _waste_to_tableau(self):
        if not self.waste:
            return []
        face, suit, is_up = self.waste[-1]
        moves = []
        for t_idx, col in enumerate(self.tableau):
            if not col:
                if face != 12:
                    continue
            else:
                top_face, top_suit, top_up = col[-1]
                if not top_up or suit == top_suit or suit + top_suit == 3 or face != top_face - 1:
                    continue
            new_stock = self.stock
            new_waste = self.waste[:-1]
            new_found = [list(f) for f in self.foundations]
            new_tab = [list(c) for c in self.tableau]
            new_tab[t_idx].append((face, suit, True))
            new_state = SolitaireState({
                'stock': new_stock,
                'waste': new_waste,
                'foundations': new_found,
                'tableau': new_tab
            })
            desc = f"Move {faces[face]} of {suits[suit]} from waste to tableau {t_idx}"
            moves.append((new_state, desc, 1))
        return moves

    def _tableau_to_foundation(self):
        moves = []
        for t_idx, col in enumerate(self.tableau):
            if not col:
                continue
            face, suit, is_up = col[-1]
            pile = list(self.foundations[suit])
            if not is_up or len(pile) != face:
                continue
            new_stock = self.stock
            new_waste = self.waste
            new_found = [list(f) for f in self.foundations]
            new_found[suit].append((face, suit, True))
            new_tab = [list(c) for c in self.tableau]
            new_tab[t_idx].pop()
            new_state = SolitaireState({
                'stock': new_stock,
                'waste': new_waste,
                'foundations': new_found,
                'tableau': new_tab
            })
            desc = f"Move {faces[face]} of {suits[suit]} from tableau {t_idx} to foundation {suit}"
            moves.append((new_state, desc, 1))
        return moves

    def _foundation_to_tableau(self):
        moves = []
        for f_idx, pile in enumerate(self.foundations):
            if not pile:
                continue
            face, suit, is_up = pile[-1]
            for t_idx, col in enumerate(self.tableau):
                if not col:
                    if face != 12:
                        continue
                else:
                    top_face, top_suit, top_up = col[-1]
                    if not top_up or suit == top_suit or suit + top_suit == 3 or face != top_face - 1:
                        continue
                new_stock = self.stock
                new_waste = self.waste
                new_found = [list(f) for f in self.foundations]
                new_found[f_idx].pop()
                new_tab = [list(c) for c in self.tableau]
                new_tab[t_idx].append((face, suit, True))
                new_state = SolitaireState({
                    'stock': new_stock,
                    'waste': new_waste,
                    'foundations': new_found,
                    'tableau': new_tab
                })
                desc = f"Move {faces[face]} of {suits[suit]} from foundation {f_idx} to tableau {t_idx}"
                moves.append((new_state, desc, 1))
        return moves

    def _tableau_to_tablaeu(self):
        moves = []
        for src_idx, col in enumerate(self.tableau):
            # scan possible run starts
            for i in range(len(col)):
                face, suit, is_up = col[i]
                if not is_up:
                    continue
                run = col[i:]

                # Pruning moves that don't unveil a face down card
                if not (i > 0 and not col[i-1][2]):
                    continue


                # now try to place onto each destination
                for dst_idx, dst in enumerate(self.tableau):
                    if dst_idx == src_idx:
                        continue
                    if not dst:
                        # allow King-to-empty
                        if face != 12:
                            continue
                    else:
                        top_face, top_suit, top_up = dst[-1]
                        if not top_up or suit == top_suit or suit + top_suit == 3 or face != top_face - 1:
                            continue

                    # build the new state
                    new_stock = self.stock
                    new_waste = self.waste
                    new_found = [list(f) for f in self.foundations]
                    new_tab   = [list(c) for c in self.tableau]
                    moving    = new_tab[src_idx][i:]
                    new_tab[src_idx] = new_tab[src_idx][:i]
                    new_tab[dst_idx].extend(moving)
                    new_state = SolitaireState({
                        'stock': new_stock,
                        'waste': new_waste,
                        'foundations': new_found,
                        'tableau': new_tab
                    })
                    desc = f"Move run starting {faces[face]} of {suits[suit]} from tableau {src_idx} to tableau {dst_idx}"
                    moves.append((new_state, desc, 1))
        return moves


    def _flip_tablaeu(self):
        moves = []
        for idx, col in enumerate(self.tableau):
            if col and not col[-1][2]:
                face, suit, is_up = col[-1]
                new_stock = self.stock
                new_waste = self.waste
                new_found = [list(f) for f in self.foundations]
                new_tab = [list(c) for c in self.tableau]
                new_tab[idx][-1] = (face, suit, True)
                new_state = SolitaireState({
                    'stock': new_stock,
                    'waste': new_waste,
                    'foundations': new_found,
                    'tableau': new_tab
                })
                desc = f"Flip tableau card at column {idx}"
                moves.append((new_state, desc, 1))
        return moves

    def successors(self):
        # Build list of progress moves (no flips of stock / waste)
        prog = []
        prog.extend(self._waste_to_foundation())
        prog.extend(self._tableau_to_foundation())
        prog.extend(self._waste_to_tableau())
        prog.extend(self._tableau_to_tablaeu())
        prog.extend(self._flip_tablaeu())

        if prog:
            moves = prog + self._flip_stock_to_waste() + self._recycle_waste_to_stock()
            moves.sort(key=lambda x: x[0]._h)
            return moves

        # Reaching here means we need to move cards back
        back = []
        back.extend(self._foundation_to_tableau())
        back.extend(self._flip_stock_to_waste())
        back.extend(self._recycle_waste_to_stock())
        back.sort(key=lambda x: x[0]._h)
        return back


    def heuristic(self) -> int:
        '''Return cached heuristic.''' 
        return self._h

    def __lt__(self, other):
        return False

    def __eq__(self, other) -> bool:
        return (self.stock, self.waste, self.foundations, self.tableau) == \
               (other.stock, other.waste, other.foundations, other.tableau)

    def __hash__(self) -> int:
        return hash((self.stock, self.waste, self.foundations, self.tableau))

# astar but basically greedy best first because of lean on heuristic
# For pure astar make w = 1
def astar(start_state: SolitaireState, w=1):
    open_set = []
    heapq.heappush(open_set, (start_state._h, 0, start_state, []))
    closed = set()
    iters = 0

    while open_set:
        iters += 1

        f, g, state, path = heapq.heappop(open_set)

        if iters > MAX_ITERS:
            return path[:10], iters, False
        if state in closed:
            continue

        closed.add(state)
        if state.is_goal():
            return path, iters, True

        for succ, move, cost in state.successors():
            if succ in closed:
                continue
            g2 = g + cost
            h2 = succ._h
            f2 = g2 + w * h2
            heapq.heappush(open_set, (f2, g2, succ, path + [move]))

    # No solution
    return [], iters, False

if __name__ == '__main__':
    # Path to Solitaire executable
    EXE_PATH = r'sol.exe'

    game_pid = sol_reader.run_solitaire(EXE_PATH)

    game_dict = sol_reader.read_game_state(game_pid)
    start_state = SolitaireState(game_dict)

    solution = astar(start_state)