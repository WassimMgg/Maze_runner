# Maze Solver — DFS & BFS

An interactive Python/Tkinter app that finds a route through a maze from a start cell **A** to an exit **B** using two classic search algorithms, and animates the search so you can see how each one explores the grid.

- **DFS** — depth-first search (stack-based)
- **BFS** — breadth-first search (queue-based; always finds the shortest route)

Built with only the Python standard library (`tkinter`) — nothing to install.

## Features

- Step-by-step animation of the search, with an adjustable speed.
- **Statistics** panel: route length, cells in route, cells explored, and run time.
- **Compare DFS vs BFS** side by side.
- **Maze editor** — draw your own walls by clicking and dragging, and place A / B.
- **Random maze generator** (recursive backtracker — always solvable).
- **Load a maze** from a `.txt` / `.tab` file.

## Run

```bash
python maze_solver.py
```

## Maze file format

```
even lines (0, 2, 4, …) -> horizontal walls ( - )
odd lines  (1, 3, 5, …) -> vertical walls   ( | )
last two lines          -> entrance and exit as  row,column
```

See `maze.txt` for an example.

---

*Made for an Artificial Intelligence lab, 2025/2026.*
