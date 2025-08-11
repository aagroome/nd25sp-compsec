import threading
import tkinter as tk
from tkinter import ttk, messagebox
import sol_alg
import sol_reader

class SolitaireSolverApp(tk.Tk):
    def __init__(self, exe_path):
        super().__init__()
        self.title("Solitaire Solver")
        self.geometry("500x420")
        self.resizable(False, False)

        self.exe_path = exe_path
        self.pid = None            # game process PID
        self.solution = []         # list of moves
        self.iters = None          # iterations taken
        self.success = False       # whether full solution was found
        self.current_index = 0     # for step-by-step view
        self.weight = 1.0          # heuristic weight
        self.max_iters = sol_alg.MAX_ITERS  # iteration cap
        self._create_start_frame()

    def _create_start_frame(self):
        self._clear_frame()
        frame = tk.Frame(self)
        frame.pack(expand=True)
        tk.Button(
            frame,
            text="Start Game & Set Parameters",
            font=("Helvetica", 18),
            command=self._start_game
        ).pack()

    def _start_game(self):
        # launch solitaire once
        try:
            self.pid = sol_reader.run_solitaire(self.exe_path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to launch game: {e}")
            return
        # enter weight & max_iterations
        self._create_param_frame()

    def _create_param_frame(self):
        self._clear_frame()
        frame = tk.Frame(self)
        frame.pack(expand=True, pady=10)
        tk.Label(
            frame, text="Set heuristic weight (w):", font=("Helvetica", 14)
        ).grid(row=0, column=0, sticky='e', pady=5)
        self.weight_var = tk.StringVar(value=str(self.weight))
        tk.Entry(
            frame, textvariable=self.weight_var, font=("Helvetica", 14), width=10
        ).grid(row=0, column=1, pady=5)

        tk.Label(
            frame, text="Max iterations:", font=("Helvetica", 14)
        ).grid(row=1, column=0, sticky='e', pady=5)
        self.maxiter_var = tk.StringVar(value=str(self.max_iters))
        tk.Entry(
            frame, textvariable=self.maxiter_var, font=("Helvetica", 14), width=10
        ).grid(row=1, column=1, pady=5)

        tk.Button(
            frame, text="Run Search", font=("Helvetica", 14),
            command=self._begin_search
        ).grid(row=2, column=0, columnspan=2, pady=(10,0))

    def _begin_search(self):
        # validate w and max_iters
        try:
            self.weight = float(self.weight_var.get())
            maxit = int(self.maxiter_var.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter valid numbers.")
            return
        self.max_iters = maxit
        sol_alg.MAX_ITERS = maxit  # update solver cap dynamically
        # start search
        self._create_loading_frame()
        threading.Thread(target=self._run_search, daemon=True).start()

    def _create_loading_frame(self):
        self._clear_frame()
        frame = tk.Frame(self)
        frame.pack(expand=True, pady=20)
        tk.Label(
            frame, text="Searching for solution...", font=("Helvetica", 14)
        ).pack(pady=(0,10))
        self.progress = ttk.Progressbar(frame, mode='indeterminate')
        self.progress.pack(fill='x', padx=20)
        self.progress.start()

    def _run_search(self):
        # read current game state
        game_dict = sol_reader.read_game_state(self.pid)
        start_state = sol_alg.SolitaireState(game_dict)
        sol, iters, success = sol_alg.astar(start_state, self.weight)
        self.solution = sol
        self.iters = iters
        self.success = success
        self.after(0, self._on_solution_ready)

    def _on_solution_ready(self):
        self.progress.stop()
        self._create_summary_frame()

    def _create_summary_frame(self):
        self._clear_frame()
        frame = tk.Frame(self)
        frame.pack(expand=True, pady=20)

        if not self.success:
            tk.Label(
                frame,
                text=(
                    "Could not find a full solution within the iteration cap."
                    "\nHere are suggested moves to try (in order):"
                ),
                wraplength=460,
                font=("Helvetica", 12),
                justify='left'
            ).pack(pady=(0,10))
            moves_text = "\n".join(
                f"{i+1}. {move}" for i, move in enumerate(self.solution)
            ) or "(no suggestions)"
            tk.Label(
                frame,
                text=moves_text,
                wraplength=460,
                font=("Helvetica", 10),
                justify='left'
            ).pack(pady=(0,10))
            # retry and adjust parameters
            btn_frame = tk.Frame(frame)
            btn_frame.pack(pady=(5,0))
            tk.Button(
                btn_frame, text="Retry", font=("Helvetica", 14),
                command=self._begin_search
            ).grid(row=0, column=0, padx=5)
            tk.Button(
                btn_frame, text="Adjust Params", font=("Helvetica", 14),
                command=self._create_param_frame
            ).grid(row=0, column=1, padx=5)
            return

        # on success: offer continue and adjust options
        iters_text = str(self.iters)
        length = len(self.solution)
        summary = (
            f"Iterations: {iters_text}/{self.max_iters}\n"
            f"Path length: {length}\nw = {self.weight}\nmax iters = {self.max_iters}"
        )
        tk.Label(
            frame,
            text=summary,
            font=("Helvetica", 14),
            justify='center'
        ).pack(pady=(0,10))
        btn_frame = tk.Frame(frame)
        btn_frame.pack()
        tk.Button(
            btn_frame, text="Continue to Steps", font=("Helvetica", 14),
            command=self._create_solution_frame
        ).grid(row=0, column=0, padx=5)
        tk.Button(
            btn_frame, text="Adjust Params", font=("Helvetica", 14),
            command=self._create_param_frame
        ).grid(row=0, column=1, padx=5)

    def _create_solution_frame(self):
        self._clear_frame()
        self.current_index = 0
        frame = tk.Frame(self)
        frame.pack(expand=True, pady=20)
        self.instr_label = tk.Label(frame, text="", wraplength=460, font=("Helvetica", 12))
        self.instr_label.pack(pady=(0,10))
        btn_frame = tk.Frame(frame)
        btn_frame.pack()
        self.prev_btn = tk.Button(btn_frame, text="Previous", command=self.prev_step)
        self.prev_btn.grid(row=0, column=0, padx=5)
        self.next_btn = tk.Button(btn_frame, text="Next", command=self.next_step)
        self.next_btn.grid(row=0, column=1, padx=5)
        self._update_instruction()

    def prev_step(self):
        if self.current_index > 0:
            self.current_index -= 1
            self._update_instruction()

    def next_step(self):
        if self.current_index < len(self.solution)-1:
            self.current_index += 1
            self._update_instruction()

    def _update_instruction(self):
        text = (
            f"Step {self.current_index+1}/{len(self.solution)}:\n{self.solution[self.current_index]}"
            if self.solution else "No moves available."
        )
        self.instr_label.config(text=text)
        self.prev_btn.config(state='normal' if self.current_index>0 else 'disabled')
        self.next_btn.config(state='normal' if self.current_index<len(self.solution)-1 else 'disabled')

    def _clear_frame(self):
        for w in self.winfo_children():
            w.destroy()

if __name__ == "__main__":
    EXE_PATH = r"sol.exe"
    app = SolitaireSolverApp(EXE_PATH)
    app.mainloop()
