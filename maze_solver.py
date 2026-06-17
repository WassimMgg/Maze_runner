"""
Maze Solver - DFS & BFS
Artificial Intelligence Laboratory 2025/2026

Reads a maze from a text file (RSES-style .tab format) and finds a route
from the entrance (A) to the exit (B) using two search methods:
    DFS - depth-first search, uses a stack
    BFS - breadth-first search, uses a queue

Runs with only the Python standard library (tkinter), so there is nothing
to install. Just run:  python maze_solver.py
"""

import tkinter as tk
from tkinter import filedialog
from collections import deque
import time
import random

# ---------------------------------------------------------------------------
# The default maze, in the format the assignment describes.
#   even line index (0,2,4..) -> horizontal walls ( '-' )
#   odd line index  (1,3,5..) -> vertical walls   ( '|' )
#   last two lines  -> entrance and exit as  row,column
# ---------------------------------------------------------------------------
DEFAULT_MAZE = """\
 - - - - - - - -
|   |         | |
 -     - -
|   | | |   | | |
   -       -
| | |   |       |
     -       -
| |           | |
   -   - - -
|     |       | |
 -       - - -
|       | |   | |
   - -
|         | |   |
 - - - -     - -
|               |
 - - - - - - - -
0,0
0,4"""


class MazeApp:
    def __init__(self, root):
        self.root = root
        self.maze = None           # dict: N, hwall, vwall, start, goal
        self.frames = []           # animation frames
        self.frame_i = 0
        self.anim_id = None

        # editor state
        self.edit_walls = False    # are we in "draw walls" mode?
        self.place_target = None   # "A" or "B" when waiting to place start/goal
        self.draw_value = None     # while dragging: are we adding or erasing walls?

        root.title("Maze Solver - DFS & BFS")
        root.configure(bg="#f4f1ea")

        # ---- left: the canvas where we draw the maze ----
        left = tk.Frame(root, bg="#f4f1ea")
        left.grid(row=0, column=0, padx=16, pady=16)
        self.canvas = tk.Canvas(left, width=520, height=520, bg="white",
                                highlightthickness=1, highlightbackground="#d8d2c6")
        self.canvas.pack()
        # mouse events for drawing your own maze
        self.canvas.bind("<Button-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        tk.Label(left, text="A = start   B = exit   blue line = route",
                 bg="#f4f1ea", fg="#6b655c").pack(pady=(8, 0))

        # ---- maze editor toolbar (under the canvas) ----
        edit = tk.Frame(left, bg="#f4f1ea")
        edit.pack(pady=(10, 0))
        tk.Label(edit, text="Draw your own:", bg="#f4f1ea", fg="#6b655c").pack(side="left", padx=(0, 6))
        tk.Button(edit, text="Blank grid", command=self.blank_grid).pack(side="left", padx=2)
        self.edit_btn = tk.Button(edit, text="Edit walls: OFF", command=self.toggle_edit)
        self.edit_btn.pack(side="left", padx=2)
        tk.Button(edit, text="Place A", command=lambda: self.arm_place("A")).pack(side="left", padx=2)
        tk.Button(edit, text="Place B", command=lambda: self.arm_place("B")).pack(side="left", padx=2)
        self.hint = tk.Label(left, text="Turn \"Edit walls\" on, then click or drag on the lines between cells.",
                             bg="#f4f1ea", fg="#6b655c", font=("Segoe UI", 9))
        self.hint.pack(pady=(6, 0))

        # ---- right: the controls ----
        side = tk.Frame(root, bg="#f4f1ea")
        side.grid(row=0, column=1, sticky="n", padx=(0, 16), pady=16)

        tk.Button(side, text="Run DFS  (stack)", width=22,
                  command=lambda: self.run("DFS")).pack(pady=2)
        tk.Button(side, text="Run BFS  (queue)", width=22,
                  command=lambda: self.run("BFS")).pack(pady=2)
        tk.Button(side, text="Step >", width=22, command=self.step).pack(pady=2)
        tk.Button(side, text="Reset", width=22, command=self.reset).pack(pady=2)

        tk.Label(side, text="Animation speed", bg="#f4f1ea",
                 fg="#6b655c").pack(pady=(10, 0))
        self.speed = tk.Scale(side, from_=1, to=60, orient="horizontal", length=200)
        self.speed.set(25)
        self.speed.pack()

        tk.Button(side, text="Compare DFS vs BFS", width=22,
                  command=self.compare).pack(pady=(10, 2))
        tk.Button(side, text="New random maze", width=22,
                  command=self.generate_maze).pack(pady=2)
        tk.Button(side, text="Load maze file...", width=22,
                  command=self.load_file).pack(pady=2)

        # ---- statistics ----
        stats = tk.LabelFrame(side, text="Statistics", bg="#f4f1ea", fg="#23201b",
                              padx=8, pady=6)
        stats.pack(pady=12, fill="x")
        self.lbl = {}
        for keyname in ["Method", "Route length (moves)", "Cells in route",
                        "Cells explored", "Time"]:
            row = tk.Frame(stats, bg="#f4f1ea")
            row.pack(fill="x")
            tk.Label(row, text=keyname, bg="#f4f1ea", fg="#6b655c",
                     anchor="w").pack(side="left")
            v = tk.Label(row, text="-", bg="#f4f1ea", fg="#23201b", anchor="e")
            v.pack(side="right")
            self.lbl[keyname] = v

        # ---- step log ----
        tk.Label(side, text="Algorithm steps", bg="#f4f1ea",
                 fg="#6b655c").pack(anchor="w")
        self.log = tk.Text(side, width=34, height=9, font=("Consolas", 9),
                           bg="#fbfaf6", fg="#444")
        self.log.pack()

        # start up
        self.load_maze(DEFAULT_MAZE)

    # =======================================================================
    # PARSING
    # =======================================================================
    def parse_maze(self, text):
        lines = text.replace("\r", "").split("\n")
        while lines and lines[-1].strip() == "":
            lines.pop()

        exit_line = lines.pop()
        ent_line = lines.pop()
        er, ec = (int(x) for x in ent_line.split(","))
        xr, xc = (int(x) for x in exit_line.split(","))

        n_horiz = sum(1 for i in range(len(lines)) if i % 2 == 0)
        N = n_horiz - 1

        hwall = [[False] * N for _ in range(N + 1)]
        vwall = [[False] * (N + 1) for _ in range(N)]

        for i, line in enumerate(lines):
            if i % 2 == 0:                       # horizontal walls
                r = i // 2
                for k, ch in enumerate(line):
                    if ch == "-":
                        c = k // 2
                        if 0 <= c < N:
                            hwall[r][c] = True
            else:                                # vertical walls
                r = (i - 1) // 2
                for k, ch in enumerate(line):
                    if ch == "|":
                        b = k // 2
                        if 0 <= b <= N:
                            vwall[r][b] = True

        return {"N": N, "hwall": hwall, "vwall": vwall,
                "start": (er, ec), "goal": (xr, xc)}

    # =======================================================================
    # WHICH CELLS CAN I MOVE TO?  (order: up, left, down, right)
    # =======================================================================
    def neighbours(self, r, c):
        N = self.maze["N"]
        hwall = self.maze["hwall"]
        vwall = self.maze["vwall"]
        out = []
        if r > 0 and not hwall[r][c]:        out.append((r - 1, c))   # up
        if c > 0 and not vwall[r][c]:        out.append((r, c - 1))   # left
        if r < N - 1 and not hwall[r + 1][c]: out.append((r + 1, c))  # down
        if c < N - 1 and not vwall[r][c + 1]: out.append((r, c + 1))  # right
        return out

    # =======================================================================
    # THE SEARCH (DFS = stack, BFS = queue; that one choice is the difference)
    # =======================================================================
    def search(self, method):
        start = self.maze["start"]
        goal = self.maze["goal"]

        frontier = deque([start])
        came_from = {start: None}
        visit_order = []

        t0 = time.perf_counter()
        while frontier:
            cur = frontier.pop() if method == "DFS" else frontier.popleft()
            visit_order.append(cur)
            if cur == goal:
                break

            nbs = self.neighbours(*cur)
            if method == "DFS":          # reverse so 'up' is on top of the stack
                nbs = nbs[::-1]
            for nb in nbs:
                if nb not in came_from:
                    came_from[nb] = cur
                    frontier.append(nb)
        elapsed = (time.perf_counter() - t0) * 1000  # ms

        # rebuild the route by walking back from the goal
        path = None
        if goal in came_from:
            path = []
            cur = goal
            while cur is not None:
                path.append(cur)
                cur = came_from[cur]
            path.reverse()

        return visit_order, path, elapsed

    # =======================================================================
    # DRAWING
    # =======================================================================
    def draw(self, visited=None, path=None, current=None):
        c = self.canvas
        c.delete("all")
        N = self.maze["N"]
        hwall = self.maze["hwall"]
        vwall = self.maze["vwall"]
        start = self.maze["start"]
        goal = self.maze["goal"]

        pad, size = self._geom()
        x = lambda col: pad + col * size
        y = lambda row: pad + row * size

        def box(r, col, color):
            c.create_rectangle(x(col) + 1, y(r) + 1, x(col + 1) - 1, y(r + 1) - 1,
                               fill=color, width=0)

        if visited:
            for (r, col) in visited:
                box(r, col, "#cfe3f2")
        if path:
            for (r, col) in path:
                box(r, col, "#3a7bd5")
        if current:
            box(current[0], current[1], "#e8973a")

        box(start[0], start[1], "#2e7d4f")
        box(goal[0], goal[1], "#c0392b")
        c.create_text(x(start[1]) + size / 2, y(start[0]) + size / 2,
                      text="A", fill="white", font=("Georgia", int(size * 0.4), "bold"))
        c.create_text(x(goal[1]) + size / 2, y(goal[0]) + size / 2,
                      text="B", fill="white", font=("Georgia", int(size * 0.4), "bold"))

        # walls
        for r in range(N + 1):
            for col in range(N):
                if hwall[r][col]:
                    c.create_line(x(col), y(r), x(col + 1), y(r), width=3, fill="#2a2620")
        for r in range(N):
            for b in range(N + 1):
                if vwall[r][b]:
                    c.create_line(x(b), y(r), x(b), y(r + 1), width=3, fill="#2a2620")

    # =======================================================================
    # UI GLUE
    # =======================================================================
    def _build_frames(self, visit_order, path):
        frames = []
        visited = []
        for cell in visit_order:
            visited.append(cell)
            frames.append((list(visited), cell, None))
        frames.append((list(visited), None, path))   # final frame shows the route
        return frames

    def run(self, method):
        self.stop()
        visit_order, path, elapsed = self.search(method)
        self.show_stats(method, visit_order, path, elapsed)
        self.log_steps(method, visit_order, path)
        self.frames = self._build_frames(visit_order, path)
        self.frame_i = 0
        self._tick()

    def _tick(self):
        if self.frame_i >= len(self.frames):
            self.anim_id = None
            return
        visited, current, path = self.frames[self.frame_i]
        self.draw(visited=visited, current=current, path=path)
        self.frame_i += 1
        delay = max(8, 65 - self.speed.get())
        self.anim_id = self.root.after(delay, self._tick)

    def step(self):
        self.stop()
        if not self.frames:                  # nothing built yet -> prepare DFS, paused
            visit_order, path, elapsed = self.search("DFS")
            self.show_stats("DFS", visit_order, path, elapsed)
            self.log_steps("DFS", visit_order, path)
            self.frames = self._build_frames(visit_order, path)
            self.frame_i = 0
        if self.frame_i < len(self.frames):
            visited, current, path = self.frames[self.frame_i]
            self.draw(visited=visited, current=current, path=path)
            self.frame_i += 1

    def compare(self):
        self.stop()
        d_order, d_path, d_time = self.search("DFS")
        b_order, b_path, b_time = self.search("BFS")
        d_moves = len(d_path) - 1 if d_path else "no route"
        b_moves = len(b_path) - 1 if b_path else "no route"
        self.log.delete("1.0", "end")
        self.log.insert("end",
            "DFS: route %s moves, explored %d cells, %.2f ms\n"
            % (d_moves, len(d_order), d_time))
        self.log.insert("end",
            "BFS: route %s moves, explored %d cells, %.2f ms\n"
            % (b_moves, len(b_order), b_time))
        self.log.insert("end",
            "BFS always finds the shortest route; DFS usually does not.")
        self.run("BFS")

    def show_stats(self, method, visit_order, path, elapsed):
        self.lbl["Method"].config(text=method)
        self.lbl["Cells explored"].config(text=str(len(visit_order)))
        self.lbl["Time"].config(text="%.2f ms" % elapsed)
        if path:
            self.lbl["Route length (moves)"].config(text=str(len(path) - 1))
            self.lbl["Cells in route"].config(text=str(len(path)))
        else:
            self.lbl["Route length (moves)"].config(text="no route")
            self.lbl["Cells in route"].config(text="no route")

    def log_steps(self, method, visit_order, path):
        self.log.delete("1.0", "end")
        self.log.insert("end", "%s: from %s to %s\n"
                        % (method, self.maze["start"], self.maze["goal"]))
        for i, cell in enumerate(visit_order, 1):
            self.log.insert("end", "  step %d: visit %s\n" % (i, cell))
        if path:
            self.log.insert("end", "Route found: %d moves, %d cells.\n"
                            % (len(path) - 1, len(path)))
        else:
            self.log.insert("end", "No route exists.\n")

    def stop(self):
        if self.anim_id:
            self.root.after_cancel(self.anim_id)
            self.anim_id = None

    def reset(self):
        self.stop()
        self.frames = []
        self.frame_i = 0
        for v in self.lbl.values():
            v.config(text="-")
        self.log.delete("1.0", "end")
        self.draw()

    def load_file(self):
        fname = filedialog.askopenfilename(
            filetypes=[("Maze files", "*.tab *.txt"), ("All files", "*.*")])
        if not fname:
            return
        with open(fname, "r") as f:
            self.load_maze(f.read())

    def load_maze(self, text):
        self.stop()
        self.frames = []
        self.frame_i = 0
        self.maze = self.parse_maze(text)
        self.reset()

    # =======================================================================
    # RANDOM MAZE GENERATOR (recursive backtracker -> always solvable)
    # =======================================================================
    def generate_maze(self, N=8):
        # Start with every wall present, then carve passages.
        hwall = [[True] * N for _ in range(N + 1)]
        vwall = [[True] * (N + 1) for _ in range(N)]

        # Carve a "perfect" maze: from each cell, knock down a wall into a
        # random unvisited neighbour. Done with a stack instead of recursion.
        visited = [[False] * N for _ in range(N)]
        stack = [(0, 0)]
        visited[0][0] = True
        while stack:
            r, c = stack[-1]
            opts = []
            if r > 0 and not visited[r - 1][c]:     opts.append((-1, 0))
            if c > 0 and not visited[r][c - 1]:     opts.append((0, -1))
            if r < N - 1 and not visited[r + 1][c]: opts.append((1, 0))
            if c < N - 1 and not visited[r][c + 1]: opts.append((0, 1))
            if not opts:
                stack.pop()                 # dead end -> back up
                continue
            dr, dc = random.choice(opts)
            nr, nc = r + dr, c + dc
            if dr == -1:   hwall[r][c] = False        # open upward
            elif dr == 1:  hwall[r + 1][c] = False    # open downward
            elif dc == -1: vwall[r][c] = False        # open left
            elif dc == 1:  vwall[r][c + 1] = False    # open right
            visited[nr][nc] = True
            stack.append((nr, nc))

        # Knock out a few extra interior walls so there is more than one route.
        # That is what makes DFS and BFS find DIFFERENT paths.
        for _ in range(N):
            if random.random() < 0.5:
                vwall[random.randint(0, N - 1)][random.randint(1, N - 1)] = False
            else:
                hwall[random.randint(1, N - 1)][random.randint(0, N - 1)] = False

        # Pick a random start and goal that are not too close together.
        while True:
            start = (random.randint(0, N - 1), random.randint(0, N - 1))
            goal = (random.randint(0, N - 1), random.randint(0, N - 1))
            if abs(start[0] - goal[0]) + abs(start[1] - goal[1]) >= N:
                break

        self.stop()
        self.frames = []
        self.frame_i = 0
        self.maze = {"N": N, "hwall": hwall, "vwall": vwall,
                     "start": start, "goal": goal}
        self.reset()

    # =======================================================================
    # MAZE EDITOR - draw your own maze by clicking and dragging
    # =======================================================================
    def _geom(self):
        """Pixel geometry: padding and the size of one cell, in pixels."""
        pad = 20
        size = (int(self.canvas["width"]) - 2 * pad) / self.maze["N"]
        return pad, size

    def _cell_from_pixel(self, mx, my):
        """Which cell (row, col) is the mouse over? None if outside the grid."""
        pad, size = self._geom()
        c = int((mx - pad) / size)
        r = int((my - pad) / size)
        N = self.maze["N"]
        return (r, c) if 0 <= r < N and 0 <= c < N else None

    def _edge_from_pixel(self, mx, my):
        """Which wall edge is the mouse nearest? Returns (row, col, side)."""
        pad, size = self._geom()
        fx = (mx - pad) / size
        fy = (my - pad) / size
        N = self.maze["N"]
        r, c = int(fy), int(fx)
        if not (0 <= r < N and 0 <= c < N):
            return None
        dr, dc = fy - r, fx - c           # position inside the cell (0..1)
        # distance to each of the four edges; the smallest wins
        dist = {"top": dr, "bottom": 1 - dr, "left": dc, "right": 1 - dc}
        side = min(dist, key=dist.get)
        return (r, c, side)

    def _set_edge(self, edge, value):
        """Set a wall on or off. 'value' True = wall, False = open."""
        r, c, side = edge
        if side == "top":
            self.maze["hwall"][r][c] = value
        elif side == "bottom":
            self.maze["hwall"][r + 1][c] = value
        elif side == "left":
            self.maze["vwall"][r][c] = value
        elif side == "right":
            self.maze["vwall"][r][c + 1] = value

    def _get_edge(self, edge):
        r, c, side = edge
        if side == "top":    return self.maze["hwall"][r][c]
        if side == "bottom": return self.maze["hwall"][r + 1][c]
        if side == "left":   return self.maze["vwall"][r][c]
        if side == "right":  return self.maze["vwall"][r][c + 1]

    def on_press(self, event):
        # Placing the start or the exit?
        if self.place_target:
            cell = self._cell_from_pixel(event.x, event.y)
            if cell:
                if self.place_target == "A" and cell != self.maze["goal"]:
                    self.maze["start"] = cell
                elif self.place_target == "B" and cell != self.maze["start"]:
                    self.maze["goal"] = cell
            self.place_target = None
            self.hint.config(text="Turn \"Edit walls\" on, then click or drag on the lines between cells.")
            self.stop(); self.frames = []; self.draw()
            return
        # Editing walls?
        if self.edit_walls:
            edge = self._edge_from_pixel(event.x, event.y)
            if edge:
                # toggle this edge, and remember the new value so a drag paints
                # every edge the same way (all add, or all erase)
                self.draw_value = not self._get_edge(edge)
                self._set_edge(edge, self.draw_value)
                self.stop(); self.frames = []; self.draw()

    def on_drag(self, event):
        if self.edit_walls and self.draw_value is not None:
            edge = self._edge_from_pixel(event.x, event.y)
            if edge:
                self._set_edge(edge, self.draw_value)
                self.draw()

    def toggle_edit(self):
        self.edit_walls = not self.edit_walls
        self.place_target = None
        self.edit_btn.config(text="Edit walls: ON" if self.edit_walls else "Edit walls: OFF",
                             relief="sunken" if self.edit_walls else "raised")
        self.hint.config(text=("Click or drag on the lines between cells to add or remove walls."
                               if self.edit_walls else
                               "Turn \"Edit walls\" on, then click or drag on the lines between cells."))
        self.stop(); self.frames = []; self.draw()

    def arm_place(self, which):
        self.place_target = which
        self.edit_walls = False
        self.edit_btn.config(text="Edit walls: OFF", relief="raised")
        self.hint.config(text="Now click the cell where %s should go." % which)

    def blank_grid(self, N=8):
        """Start a fresh empty room (only the outer walls) so you can draw."""
        hwall = [[False] * N for _ in range(N + 1)]
        vwall = [[False] * (N + 1) for _ in range(N)]
        for c in range(N):
            hwall[0][c] = True
            hwall[N][c] = True
        for r in range(N):
            vwall[r][0] = True
            vwall[r][N] = True
        self.stop()
        self.frames = []
        self.frame_i = 0
        self.maze = {"N": N, "hwall": hwall, "vwall": vwall,
                     "start": (0, 0), "goal": (N - 1, N - 1)}
        self.reset()


if __name__ == "__main__":
    root = tk.Tk()
    MazeApp(root)
    root.mainloop()
