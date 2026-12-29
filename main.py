import tkinter as tk

from app import FantasyWorldBuilder


def main():
    """Create the Tkinter root window and run the application main loop."""
    root = tk.Tk()
    FantasyWorldBuilder(root)
    root.mainloop()


if __name__ == "__main__":
    main()
