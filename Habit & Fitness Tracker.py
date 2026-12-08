"""Habit & Fitness Tracker — single-file Tkinter classroom application.
Run with Python 3 / Thonny. Uses only standard-library modules.
A habits.db file is created automatically to persist your data.
"""
import datetime as dt
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

DB = Path(__file__).resolve().with_name('habits.db')
PURPLE = '#6535A5'
DARK = '#32184E'
LAVENDER = '#F3EDFB'
LIGHT = '#E6D8F8'
WHITE = '#FFFFFF'
TEXT = '#342449'


def connect():
    conn = sqlite3.connect(DB)
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('CREATE TABLE IF NOT EXISTS habits (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, start_date TEXT)')
    columns = {r[1] for r in conn.execute('PRAGMA table_info(habits)')}
    if 'start_date' not in columns:
        conn.execute('ALTER TABLE habits ADD COLUMN start_date TEXT')
    conn.execute('''CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        habit_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY(habit_id) REFERENCES habits(id) ON DELETE CASCADE)''')
    # Keep existing data while ensuring one daily status per habit.
    conn.execute('''DELETE FROM logs WHERE id NOT IN
        (SELECT MAX(id) FROM logs GROUP BY habit_id, date)''')
    conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS unique_habit_day ON logs(habit_id, date)')
    conn.commit()
    return conn


def streaks_for(conn, habit_id):
    """Return current and longest consecutive-day completion streaks."""
    rows = conn.execute(
        'SELECT date, status FROM logs WHERE habit_id=? ORDER BY date',
        (habit_id,)
    ).fetchall()
    completed = set()
    for day, status in rows:
        if status.lower() == 'yes':
            try:
                completed.add(dt.date.fromisoformat(day))
            except ValueError:
                pass
    today = dt.date.today()
    cursor = today if today in completed else today - dt.timedelta(days=1)
    current = 0
    while cursor in completed:
        current += 1
        cursor -= dt.timedelta(days=1)
    longest = 0
    run = 0
    previous = None
    for day in sorted(completed):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        longest = max(longest, run)
        previous = day
    return current, longest


def streak_for(conn, habit_id):
    return streaks_for(conn, habit_id)[0]


class HabitApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Habit & Fitness Tracker')
        self.geometry('1100x730')
        self.minsize(820, 610)
        self.configure(bg=LAVENDER)
        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        self.style.configure('Treeview', font=('Segoe UI', 10), rowheight=29, background=WHITE,
                             fieldbackground=WHITE, foreground=TEXT)
        self.style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'),
                             background=LIGHT, foreground=DARK)
        self.style.map('Treeview', background=[('selected', PURPLE)], foreground=[('selected', WHITE)])
        self.style.configure('TCombobox', padding=5)
        self.make_ui()
        self.refresh()

    def button(self, parent, text, command, primary=True):
        return tk.Button(parent, text=text, command=command, bg=PURPLE if primary else LIGHT,
                         fg=WHITE if primary else DARK, activebackground=DARK,
                         activeforeground=WHITE, relief='flat', cursor='hand2',
                         font=('Segoe UI', 10, 'bold'), padx=15, pady=8)

    def make_ui(self):
        header = tk.Frame(self, bg=DARK, padx=24, pady=20)
        header.pack(fill='x')
        tk.Label(header, text='HABIT & FITNESS TRACKER', bg=DARK, fg=WHITE,
                 font=('Segoe UI', 21, 'bold')).pack(anchor='w')
        tk.Label(header, text='Small steps. Strong habits. Every day counts.',
                 bg=DARK, fg='#DCC8F4', font=('Segoe UI', 11)).pack(anchor='w')

        body = tk.Frame(self, bg=LAVENDER, padx=22, pady=16)
        body.pack(fill='both', expand=True)
        stats = tk.Frame(body, bg=LAVENDER)
        stats.pack(fill='x', pady=(0, 14))
        self.stat_labels = {}
        for i, (key, caption) in enumerate((('total', 'TOTAL HABITS'), ('done', 'COMPLETED TODAY'), ('best', 'BEST CURRENT STREAK'))):
            panel = tk.Frame(stats, bg=WHITE, padx=18, pady=12, highlightbackground=LIGHT, highlightthickness=1)
            panel.grid(row=0, column=i, sticky='ew', padx=(0, 10) if i < 2 else 0)
            stats.grid_columnconfigure(i, weight=1)
            tk.Label(panel, text=caption, bg=WHITE, fg=PURPLE, font=('Segoe UI', 9, 'bold')).pack(anchor='w')
            value = tk.Label(panel, text='0', bg=WHITE, fg=DARK, font=('Segoe UI', 24, 'bold'))
            value.pack(anchor='w')
            self.stat_labels[key] = value

        # Date controls are visible beside the Add Habit form. They control BOTH
        # the habit's starting date and the day being logged.
        addbar = tk.Frame(body, bg=WHITE, padx=14, pady=12)
        addbar.pack(fill='x', pady=(0, 12))
        tk.Label(addbar, text='New habit:', bg=WHITE, fg=TEXT,
                 font=('Segoe UI', 11, 'bold')).pack(side='left')
        self.name_var = tk.StringVar()
        entry = ttk.Entry(addbar, textvariable=self.name_var, font=('Segoe UI', 11))
        entry.pack(side='left', fill='x', expand=True, padx=12)
        entry.bind('<Return>', lambda event: self.add_habit())
        self.button(addbar, '+ Add Habit', self.add_habit).pack(side='left')

        datebar = tk.Frame(body, bg=WHITE, padx=14, pady=10)
        datebar.pack(fill='x', pady=(0, 12))
        tk.Label(datebar, text='Choose date:', bg=WHITE, fg=TEXT,
                 font=('Segoe UI', 11, 'bold')).pack(side='left', padx=(0, 10))
        today = dt.date.today()
        self.year_var = tk.StringVar(value=str(today.year))
        self.month_var = tk.StringVar(value=f'{today.month:02d}')
        self.day_var = tk.StringVar(value=f'{today.day:02d}')
        for var, values, width in (
            (self.year_var, [str(y) for y in range(today.year, today.year - 21, -1)], 7),
            (self.month_var, [f'{m:02d}' for m in range(1, 13)], 5),
            (self.day_var, [f'{d:02d}' for d in range(1, 32)], 5),
        ):
            picker = ttk.Combobox(datebar, textvariable=var, values=values,
                                  width=width, state='readonly')
            picker.pack(side='left', padx=(0, 6))
            picker.bind('<<ComboboxSelected>>', lambda event: self.refresh())
        self.button(datebar, 'Today', self.set_today, False).pack(side='left', padx=5)
        tk.Label(datebar, text='Date applies to adding and logging habits',
                 bg=WHITE, fg=PURPLE, font=('Segoe UI', 9)).pack(side='left', padx=8)

        tabs = ttk.Notebook(body)
        tabs.pack(fill='both', expand=True)
        habits_tab = tk.Frame(tabs, bg=WHITE, padx=12, pady=12)
        logs_tab = tk.Frame(tabs, bg=WHITE, padx=12, pady=12)
        streaks_tab = tk.Frame(tabs, bg=WHITE, padx=12, pady=12)
        tabs.add(habits_tab, text='  My Habits  ')
        tabs.add(logs_tab, text='  Progress History  ')
        tabs.add(streaks_tab, text='  Streaks  ')

        self.habit_tree = ttk.Treeview(habits_tab, columns=('id', 'habit', 'start', 'today'), show='headings', selectmode='browse')
        for key, title, width in [('id', 'ID', 55), ('habit', 'Habit', 270), ('start', 'Start Date', 125), ('today', 'Selected Date Status', 170)]:
            self.habit_tree.heading(key, text=title)
            self.habit_tree.column(key, width=width, anchor='w' if key == 'habit' else 'center')
        self.habit_tree.pack(fill='both', expand=True)
        actions = tk.Frame(habits_tab, bg=WHITE, pady=10)
        actions.pack(fill='x')
        self.button(actions, '✓ Mark Completed', lambda: self.log_selected('yes')).pack(side='left', padx=(0, 8))
        self.button(actions, '✕ Not Completed', lambda: self.log_selected('no'), False).pack(side='left', padx=(0, 8))
        self.button(actions, 'Delete Selected', self.delete_selected, False).pack(side='right')

        self.log_tree = ttk.Treeview(logs_tab, columns=('habit', 'date', 'status'), show='headings')
        for key, title, width in [('habit', 'Habit', 300), ('date', 'Date', 150), ('status', 'Status', 180)]:
            self.log_tree.heading(key, text=title)
            self.log_tree.column(key, width=width)
        self.log_tree.pack(fill='both', expand=True)
        tk.Label(logs_tab, text='Entries are saved automatically. Logging again for the same date updates its status.',
                 bg=WHITE, fg=TEXT, font=('Segoe UI', 9)).pack(anchor='w', pady=8)

        self.streak_tree = ttk.Treeview(streaks_tab, columns=('habit', 'days', 'longest'), show='headings')
        self.streak_tree.heading('habit', text='Habit')
        self.streak_tree.heading('days', text='Current Streak (days)')
        self.streak_tree.column('habit', width=400)
        self.streak_tree.column('days', width=180, anchor='center')
        self.streak_tree.heading('longest', text='Longest Streak (days)')
        self.streak_tree.column('longest', width=180, anchor='center')
        self.streak_tree.pack(fill='both', expand=True)
        tk.Label(streaks_tab, text='A streak counts consecutive completed calendar days, including yesterday if today is not logged yet.',
                 bg=WHITE, fg=TEXT, font=('Segoe UI', 9), wraplength=700).pack(anchor='w', pady=8)
        tk.Label(body, text='Your progress is stored locally in habits.db', bg=LAVENDER,
                 fg='#76658B', font=('Segoe UI', 9)).pack(anchor='e', pady=(9, 0))

    def add_habit(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning('Missing name', 'Please enter a habit name.')
            return
        start_date = self.selected_date()
        if start_date is None:
            return
        with connect() as conn:
            if conn.execute('SELECT 1 FROM habits WHERE LOWER(name)=LOWER(?)', (name,)).fetchone():
                messagebox.showinfo('Already exists', 'This habit is already on your list.')
                return
            conn.execute('INSERT INTO habits(name,start_date) VALUES (?,?)', (name, start_date))
        self.name_var.set('')
        self.refresh()

    def selected(self):
        selection = self.habit_tree.selection()
        if not selection:
            messagebox.showinfo('Select a habit', 'Please select a habit from the table first.')
            return None
        return int(self.habit_tree.item(selection[0], 'values')[0])

    def set_today(self):
        today = dt.date.today()
        self.year_var.set(str(today.year))
        self.month_var.set(f'{today.month:02d}')
        self.day_var.set(f'{today.day:02d}')
        self.refresh()

    def selected_date(self, warn=True):
        try:
            day = dt.date(int(self.year_var.get()), int(self.month_var.get()), int(self.day_var.get()))
            if day > dt.date.today():
                raise ValueError('Future dates are not allowed.')
            return day.isoformat()
        except ValueError:
            if warn:
                messagebox.showwarning('Invalid date',
                    'Choose a valid year, month and day, not later than today.')
            return None

    def log_selected(self, status):
        habit_id = self.selected()
        if habit_id is None:
            return
        today = self.selected_date()
        if today is None:
            return
        with connect() as conn:
            conn.execute('''INSERT INTO logs(habit_id,date,status) VALUES(?,?,?)
                ON CONFLICT(habit_id,date) DO UPDATE SET status=excluded.status''',
                (habit_id, today, status))
        self.refresh()

    def delete_selected(self):
        habit_id = self.selected()
        if habit_id is None:
            return
        if not messagebox.askyesno('Delete habit', 'Delete this habit and all its history?'):
            return
        with connect() as conn:
            conn.execute('DELETE FROM habits WHERE id=?', (habit_id,))
        self.refresh()

    def refresh(self):
        selected_day = self.selected_date()
        if selected_day is None:
            return
        for tree in (self.habit_tree, self.log_tree, self.streak_tree):
            for item in tree.get_children():
                tree.delete(item)
        with connect() as conn:
            habits = conn.execute('SELECT id,name,start_date FROM habits ORDER BY name COLLATE NOCASE').fetchall()
            today = dt.date.today().isoformat()
            completed_today = conn.execute('SELECT COUNT(*) FROM logs WHERE date=? AND status=?', (today, 'yes')).fetchone()[0]
            best = 0
            for habit_id, name, start_date in habits:
                result = conn.execute('SELECT status FROM logs WHERE habit_id=? AND date=?', (habit_id, selected_day)).fetchone()
                label = 'Completed' if result and result[0] == 'yes' else 'Not completed' if result else 'Not logged'
                self.habit_tree.insert('', 'end', values=(habit_id, name, start_date or '—', label))
                streak, longest = streaks_for(conn, habit_id)
                best = max(best, streak)
                self.streak_tree.insert('', 'end', values=(name, streak, longest))
            logs = conn.execute('''SELECT h.name,l.date,l.status FROM logs l
                JOIN habits h ON h.id=l.habit_id ORDER BY l.date DESC,l.id DESC''').fetchall()
            for name, day, status in logs:
                self.log_tree.insert('', 'end', values=(name, day, 'Completed' if status == 'yes' else 'Not completed'))
        self.stat_labels['total'].config(text=str(len(habits)))
        self.stat_labels['done'].config(text=str(completed_today))
        self.stat_labels['best'].config(text=f'{best} days')


if __name__ == '__main__':
    HabitApp().mainloop()