import tkinter as tk
from tkinter import messagebox
import threading
import time
import random
import json
import os
import uuid

# =======================
DATA_DIR = "data"
SAVE_FILE = f"{DATA_DIR}/savegame.json"
MAX_PEOPLE = 30
GRID_SIZE = 5
CELL_SIZE = 100

LEVELS = {
    "⚪ bianco": {"people": 1, "time": 5, "points": 5, "color": "#e6e6e6"},
    "🟢 verde": {"people": 3, "time": 8, "points": 10, "color": "#00c800"},
    "🟡 giallo": {"people": 5, "time": 12, "points": 20, "color": "#e6e600"},
    "🔴 rosso": {"people": 8, "time": 18, "points": 40, "color": "#ff4500"},
    "⚫ nero": {"people": 12, "time": 25, "points": 80, "color": "#333333"}
}

DIFFICULTY = {"Facile": 8, "Medio": 5, "Difficile": 3}
WAIT_TIME = 15
GAME_DURATION = 420   # 7 minuti

lock = threading.Lock()

available_people = MAX_PEOPLE
score = 0
missions_succeeded = 0
missions_not_answered = 0
missions_failed = 0
difficulty = "Medio"
events = []
running = True
time_left = GAME_DURATION
game_over_triggered = False  # evita multipli Game Over

# =======================
def ensure_data():
    os.makedirs(DATA_DIR, exist_ok=True)

def save_game():
    with open(SAVE_FILE, "w") as f:
        json.dump({
            "people": available_people,
            "score": score,
            "missions_succeeded": missions_succeeded,
            "missions_not_answered": missions_not_answered,
            "missions_failed": missions_failed,
            "difficulty": difficulty,
            "events": events,
            "time_left": time_left
        }, f, indent=4)

def load_game():
    global available_people, score, difficulty, events, time_left
    global missions_succeeded, missions_not_answered, missions_failed
    if not os.path.exists(SAVE_FILE):
        return False
    with open(SAVE_FILE, "r") as f:
        data = json.load(f)
        available_people = data.get("people", MAX_PEOPLE)
        score = data.get("score", 0)
        missions_succeeded = data.get("missions_succeeded", 0)
        missions_not_answered = data.get("missions_not_answered",0)
        missions_failed = data.get("missions_failed",0)
        difficulty = data.get("difficulty", "Medio")
        events = data.get("events", [])
        time_left = data.get("time_left", GAME_DURATION)
    return True

# =======================
def intervention_thread(event):
    global available_people, score, missions_failed, missions_succeeded, running
    while event["time"] > 0 and running:
        time.sleep(1)
        event["time"] -= 1
        root.after(0, refresh_gui)

    with lock:
        assigned = event["assigned"]
        required = event["required"]
        if assigned >= required:
            success_prob = 0.95
        elif assigned < required / 2:
            success_prob = 0.2
        else:
            success_prob = 0.5 + 0.45 * (assigned / required)

        if random.random() <= success_prob:
            event["status"] = "success"
            missions_succeeded += 1
            score += LEVELS[event["level"]]["points"]  # Aggiorna subito il punteggio totale
        else:
            event["status"] = "failed"
            missions_failed += 1

        available_people += assigned

    root.after(0, refresh_gui)
    time.sleep(2)
    with lock:
        if event in events:
            events.remove(event)
    save_game()
    root.after(0, refresh_gui)

def wait_timeout(event):
    global missions_not_answered
    for t in range(WAIT_TIME):
        if event["status"] != "waiting" or not running:
            return
        event["wait_time_left"] = WAIT_TIME - t
        root.after(0, refresh_gui)
        time.sleep(1)
    with lock:
        if event in events and event["status"] == "waiting":
            events.remove(event)
            missions_not_answered += 1
            root.after(0, refresh_gui)
    save_game()

def generate_event():
    level = random.choice(list(LEVELS.keys()))
    while True:
        row = random.randint(0, GRID_SIZE-1)
        col = random.randint(0, GRID_SIZE-1)
        if not any(e.get('row')==row and e.get('col')==col for e in events):
            break
    event = {
        "id": str(uuid.uuid4())[:6],
        "row": row,
        "col": col,
        "level": level,
        "required": LEVELS[level]["people"],
        "time": LEVELS[level]["time"],
        "assigned": 0,
        "status": "waiting",
        "color": LEVELS[level]["color"],
        "wait_time_left": WAIT_TIME
    }
    events.append(event)
    threading.Thread(target=wait_timeout, args=(event,), daemon=True).start()

def event_loop():
    while running:
        time.sleep(DIFFICULTY[difficulty])
        if len(events) < 10:
            generate_event()
            root.after(0, refresh_gui)

def game_timer():
    global time_left, running
    while time_left > 0 and running:
        time.sleep(1)
        time_left -= 1
        root.after(0, refresh_gui)
    running = False
    root.after(0, end_game)

def end_game():
    global running, game_over_triggered
    if game_over_triggered:  # previene finestre multiple
        return
    game_over_triggered = True

    messagebox.showinfo(
        "FINE PARTITA",
        f"⏱ Partita terminata!\n\n"
        f"Missioni riuscite: {missions_succeeded}\n"
        f"Missioni non risposte: {missions_not_answered}\n"
        f"Missioni fallite: {missions_failed}\n"
        f"⭐ Punteggio finale: {score}"
    )
    if os.path.exists(SAVE_FILE):
        os.remove(SAVE_FILE)
    running = False
    root.destroy()

# =======================
root = tk.Tk()
root.title("🧑‍🚒 Rescue Arena")

canvas = tk.Canvas(root, width=CELL_SIZE*GRID_SIZE, height=CELL_SIZE*GRID_SIZE)
canvas.pack()
lbl_info = tk.Label(root, text="")
lbl_info.pack()

def refresh_gui():
    canvas.delete("all")
    for row in range(GRID_SIZE):
        for col in range(GRID_SIZE):
            x0, y0 = col*CELL_SIZE, row*CELL_SIZE
            x1, y1 = x0+CELL_SIZE, y0+CELL_SIZE
            event_here = next((e for e in events if e.get('row')==row and e.get('col')==col), None)
            color = "#cccccc"
            text = ""
            if event_here:
                if event_here["status"] == "waiting":
                    color = event_here.get("color","#cccccc")
                    text = f"{event_here['level']}\n{event_here['assigned']}/{event_here['required']}\n⏳ {event_here['wait_time_left']}s"
                elif event_here["status"] == "running":
                    color = "#aaaaaa"
                    text = f"{event_here['level']}\n{event_here['assigned']}/{event_here['required']}\n🕒 {event_here['time']}s"
                elif event_here["status"] == "success":
                    color = "#00ff00"
                    text = f"Missione riuscita\n+{LEVELS[event_here['level']]['points']} ⭐"
                elif event_here["status"] == "failed":
                    color = "#ff0000"
                    text = "Missione fallita"
            canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="black")
            if text:
                for i, line in enumerate(text.split("\n")):
                    canvas.create_text(
                        x0 + CELL_SIZE/2,
                        y0 + CELL_SIZE/2 - 10 + i*15,
                        text=line,
                        font=("Arial", 12),
                        fill="black"
                    )
    lbl_info.config(text=f"⏱ {time_left}s   👥 Soccorritori disponibili: {available_people}    ⭐ Punteggio: {score}")
    
    if available_people <= 0 and running:
        end_game()  # chiama la funzione di fine partita una sola volta

def on_click(event_click):
    col = event_click.x // CELL_SIZE
    row = event_click.y // CELL_SIZE
    event_here = next((e for e in events if e.get('row')==row and e.get('col')==col), None)
    if event_here and event_here["status"]=="waiting":
        assign_popup(event_here)

def assign_popup(event):
    global available_people

    popup = tk.Toplevel(root)
    popup.title(f"Invia squadra zona ({event['row']+1},{event['col']+1})")

    tk.Label(popup, text=f"Livello: {event['level']}").pack()
    tk.Label(popup, text=f"Richiesti: {event['required']}").pack()
    tk.Label(popup, text=f"Scegli numero di soccorritori (1-{available_people})").pack()

    entry = tk.Entry(popup, width=5)
    entry.insert(0, str(min(event["required"], available_people)))
    entry.pack()

    def plus():
        try:
            val = int(entry.get())
        except:
            val = 1
        if val < available_people:
            entry.delete(0, tk.END)
            entry.insert(0, str(val + 1))

    def minus():
        try:
            val = int(entry.get())
        except:
            val = 1
        if val > 1:
            entry.delete(0, tk.END)
            entry.insert(0, str(val - 1))

    tk.Button(popup, text="+", command=plus).pack(side="left")
    tk.Button(popup, text="-", command=minus).pack(side="left")

    def send():
        global available_people
        nonlocal popup
        try:
            num = int(entry.get())
        except:
            messagebox.showwarning("Errore", "Inserisci un numero valido")
            return

        with lock:
            if num > available_people:
                num = available_people
            available_people -= num
            event["assigned"] = num
            event["status"] = "running"
            event["color"] = "#aaaaaa"

        popup.destroy()
        threading.Thread(target=intervention_thread, args=(event,), daemon=True).start()
        root.after(0, refresh_gui)

    tk.Button(popup, text="Invia", command=send).pack()

canvas.bind("<Button-1>", on_click)

# =======================
def start_game():
    ensure_data()
    if not load_game():
        global difficulty
        difficulty = difficulty_var.get()
    threading.Thread(target=event_loop, daemon=True).start()
    threading.Thread(target=game_timer, daemon=True).start()
    refresh_gui()

difficulty_var = tk.StringVar(value="Medio")
menu = tk.Toplevel(root)
menu.title("Seleziona difficoltà")
tk.Label(menu, text="Seleziona difficoltà").pack(pady=5)
tk.OptionMenu(menu, difficulty_var, *DIFFICULTY.keys()).pack()
tk.Button(menu, text="Avvia", command=lambda:[menu.destroy(), start_game()]).pack(pady=10)

root.mainloop()
running = False
save_game()
