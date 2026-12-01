"""
Command-line inventory tracker -- you choose the scenario.

See ../PROJECT_OVERVIEW.md to pick your stakeholder and data file. Design your own
class for one inventory item, based on what *your* stakeholder needs.
There's no single right set of attributes, and that's on purpose.

Run it from your repo's top folder (not from inside this folder):
    python3 starter/inventory.py
Before your final push you'll rename this folder to analysis/.
"""
import csv
import json
import math
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


# ---------- settings (the JSON config - read once, written once) ----------
DEFAULT_CONFIG = {
    "appName": "Diego's Restaurant",
    "debug": False,
    "prep_start": "16:30",       # prep time 4:30-5:00, hard-coded timestamps
    "rush_start": "17:00",       # dinner rush 5:00-9:00, orders pop in
    "rush_end": "21:00",
    "last_warning": "16:30",     # last useful warning, right before the rush
    "max_stock": 100,            # max for everything is 100
    "warn_at": 50,               # at half of 100, warn: running low, popular
    "restock_at": 25,            # at a quarter, restock happens in 24 hours
    "restock_wait_hours": 24,
    "orders_per_hour": 3,
    "total_tables": 10,          # 10 tables, 40 people in the 4-hour rush
    "sit_limit_minutes": 120,    # 2-hour limit on a table
    "no_show_minutes": 30,       # no order in 30 minutes, table releases
    "can_edit": True,            # only Diego can edit - true/false flag
    "review": True,              # Diego's review on (false lets him skip it)
    "shopper": "anyone but Diego",  # Diego stays to take orders
}

CATEGORIES = ["produce", "dairy", "dry goods", "protein"]

# Name variants, hard-coded, every iteration seen counts as one item.
# tomato = tomatoes, and so on. A new or unseen name is not grouped.
ALIASES = {
    "tomato": "roma tomatoes", "tomatoes": "roma tomatoes",
    "onion": "yellow onions", "onions": "yellow onions",
    "garlic": "garlic cloves",
    "potato": "russet potatoes", "potatoes": "russet potatoes",
    "basil": "fresh basil",
    "lettuce": "romaine lettuce",
    "pepper": "red bell peppers", "peppers": "red bell peppers",
    "carrot": "carrots",
    "lemon": "lemons",
    "chicken": "chicken breast",
    "beef": "ground beef",
    "salmon": "salmon fillets",
    "flour": "all-purpose flour",
    "rice": "jasmine rice",
    "salt": "kosher salt",
    "vinegar": "white vinegar",
    "oregano": "dried oregano",
    "milk": "whole milk",
    "cheddar": "cheddar cheese",
    "butter": "unsalted butter",
    "egg": "eggs",
    "cream": "heavy cream",
    "parmesan": "parmesan cheese",
}


def create_config(filename="config.json"):
    """Create the config file with Diego's settings if it is missing,
    and return its path. If it already exists, leave it alone."""
    config_path = Path(__file__).parent / filename
    config_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(config_path, "x", encoding="utf-8") as file:
            json.dump(DEFAULT_CONFIG, file, indent=4)
    except FileExistsError:
        pass
    return config_path


@dataclass
class DiegoIngredient:
    """One inventory item for Diego's restaurant.

    One of these is one ingredient on Diego's shelf: its name, how much
    is on hand, what category it sits in, and the low threshold Diego
    uses for it. Amounts are counts, NOT pounds.
    """
    name: str
    quantity: int = 0
    category: str = ""
    threshold: int = 10

    def is_low_stock(self):
        """True when this ingredient is at or below its low threshold.

        Assumption: "low" means at or below the threshold (default 10,
        higher for high-use items like tomatoes and parmesan cheese).
        The warn-at-half (50) and restock-at-a-quarter (25) levels in
        the config are the kitchen alerts, not this check.
        """
        return self.quantity <= self.threshold


def read_batch_file(filepath):
    """Read the batch file at `filepath` and return a list of its lines
    (strings), unchanged. Deciding whether a line is usable happens in
    validate_line(), not here. Returns None if the file is not there."""
    try:
        with open(filepath, encoding="utf-8") as f:
            return f.readlines()
    except FileNotFoundError:
        return None


def validate_line(line):
    """Check one line. Returns (command, name, amount, category) for a
    valid line, and None for an invalid one.

    ADD needs 4 fields: command, item, amount, category.
    REMOVE needs 3 fields: command, item, amount.
    SEARCH needs 2 fields: command, item.
    The last field of an ADD must be a real category, and the amount
    must be a number, never negative. Fake/test rows are never valid.
    """
    text = line.strip()
    if text == "":
        return None
    low = text.lower()
    if "fake" in low or "test item" in low:
        return None
    parts = next(csv.reader([low], skipinitialspace=True))
    parts = [p.strip() for p in parts]
    command = parts[0]
    if command not in ("add", "remove", "search"):
        return None
    if command == "add" and len(parts) < 4:
        return None
    if command == "remove" and len(parts) < 3:
        return None
    if command == "search" and len(parts) < 2:
        return None
    if command == "add":
        category = parts[-1]
        if category not in CATEGORIES:
            return None
        amount_text = parts[-2]
        name = " ".join(parts[1:-2])
    elif command == "remove":
        category = None
        amount_text = parts[-1]
        name = " ".join(parts[1:-1])
    else:
        name = " ".join(parts[1:])
        if name == "":
            return None
        return ("search", ALIASES.get(name, name), None, None)
    try:
        amount = int(amount_text)
    except ValueError:
        return None
    if amount < 0:
        return None
    if name == "":
        return None
    return (command, ALIASES.get(name, name), amount, category)


def process_transactions(lines):
    """Loop over the lines, apply each valid one to the collection of
    items, and print a specific message for each line skipped. Returns
    the collection (a dict of name -> DiegoIngredient). The full
    inventory printout is print_summary's job, not this function's."""
    items = {}
    skipped = 0
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            continue
        parsed = validate_line(line)
        if parsed is None:
            print("SKIP line " + str(number) + ": " + line.strip())
            skipped += 1
            continue
        command, name, amount, category = parsed
        if command == "add":
            item = find_item(items, name)
            if item is None:
                item = DiegoIngredient(name=name, quantity=0, category=category)
                items[item.name] = item
            item.quantity += amount
        elif command == "remove":
            item = find_item(items, name)
            if item is None:
                print("SKIP line " + str(number) + ": never added -> " + line.strip())
                skipped += 1
                continue
            if amount > item.quantity:
                print("SKIP line " + str(number) + ": SHORT, only " + str(item.quantity) + " on hand -> " + line.strip())
                item.quantity = 0
                skipped += 1
                continue
            item.quantity -= amount
        else:
            item = find_item(items, name)
            on_hand = item.quantity if item is not None else 0
            print("SEARCH: " + name + " -> " + str(on_hand) + " on hand")
    print("skipped " + str(skipped) + " lines, kept " + str(len(items)) + " items")
    return items


def find_item(items, name):
    """Find one item in the collection by name. Name variants count as
    the same item (tomato = tomatoes). Returns the item, or None."""
    key = ALIASES.get(name.strip().lower(), name.strip().lower())
    return items.get(key)


def expected_use(per_order, orders_per_hour, hours):
    """How much of an ingredient should be used by check time: amount
    per order x orders per hour x hours, rounded up, because you can't
    use part of a tomato."""
    return math.ceil(per_order * orders_per_hour * hours)


def export_to_json(items, filepath="inventory.json"):
    """Write the collection to JSON. json.dump can't write the objects
    directly, so each one is turned into a dict first."""
    data = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "items": [
            {
                "name": item.name,
                "quantity": item.quantity,
                "category": item.category,
                "threshold": item.threshold,
                "low": item.is_low_stock(),
            }
            for item in sorted(items.values(), key=lambda i: i.name)
        ],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print("exported " + str(len(items)) + " items to " + str(filepath))


def print_summary(items):
    """Print the full inventory: every item, its amount, its category,
    and whether it is low. This one only prints, so it doesn't return
    anything."""
    print("--- INVENTORY: " + str(len(items)) + " items ---")
    for item in sorted(items.values(), key=lambda i: i.name):
        flag = " LOW" if item.is_low_stock() else ""
        print(item.name + ": " + str(item.quantity) + " (" + item.category + ")" + flag)


def show_window(items, config):
    """Open the Tkinter window: the stock table, low stock in red, a
    search box, the shopping list, and an export button."""
    root = tk.Tk()
    root.title("Diego's Restaurant - Inventory")

    title = tk.Label(root, text="Diego's Restaurant - Inventory", font=("Helvetica", 16, "bold"))
    title.pack(pady=8)

    columns = ("name", "category", "quantity", "status")
    tree = ttk.Treeview(root, columns=columns, show="headings", height=20)
    tree.heading("name", text="Ingredient")
    tree.heading("category", text="Category")
    tree.heading("quantity", text="On hand")
    tree.heading("status", text="Status")
    tree.column("name", width=190)
    tree.column("category", width=110)
    tree.column("quantity", width=80, anchor="center")
    tree.column("status", width=80, anchor="center")
    for item in sorted(items.values(), key=lambda i: i.name):
        status = "LOW" if item.is_low_stock() else "OK"
        tag = "low" if item.is_low_stock() else ""
        tree.insert("", "end", values=(item.name, item.category, item.quantity, status), tags=(tag,))
    tree.tag_configure("low", foreground="red")
    tree.pack(padx=12, pady=6, fill="both", expand=True)

    search_row = tk.Frame(root)
    search_row.pack(padx=12, pady=4, fill="x")
    tk.Label(search_row, text="Search:").pack(side="left")
    search_entry = tk.Entry(search_row, width=30)
    search_entry.pack(side="left", padx=6)
    result_label = tk.Label(search_row, text="")
    result_label.pack(side="left", padx=6)

    def do_search():
        item = find_item(items, search_entry.get())
        if item is None:
            result_label.config(text="not found")
        else:
            result_label.config(text=item.name + ": " + str(item.quantity) + " on hand")

    tk.Button(search_row, text="Find", command=do_search).pack(side="left")

    shop_label = tk.Label(root, text="Shopping list - buy only what the next rush needs:", font=("Helvetica", 12, "bold"))
    shop_label.pack(padx=12, pady=(8, 0), anchor="w")
    shop_text = tk.Text(root, height=6, width=60)
    shop_text.pack(padx=12, pady=4, fill="x")
    bought_anything = False
    for item in sorted(items.values(), key=lambda i: i.name):
        if item.quantity <= config["restock_at"]:
            buy = config["max_stock"] - item.quantity
            shop_text.insert("end", "BUY " + str(buy) + " x " + item.name + " (" + str(item.quantity) + " on hand)\n")
            bought_anything = True
    if not bought_anything:
        shop_text.insert("end", "Buy nothing. Everything is above a quarter.\n")
    shop_text.config(state="disabled")

    button_row = tk.Frame(root)
    button_row.pack(pady=8)
    tk.Button(button_row, text="Export JSON", command=lambda: export_to_json(items)).pack(side="left", padx=6)
    tk.Button(button_row, text="Close", command=root.destroy).pack(side="left", padx=6)

    root.mainloop()


def main():
    config_path = create_config()
    with open(config_path, encoding="utf-8") as f:
        config = json.load(f)
    data_path = Path(__file__).parent.parent / "tools" / "restaurant_transactions.txt"
    lines = read_batch_file(data_path)
    if lines is None:
        print(str(data_path) + " is not there - nothing to run, no stock, no orders")
        return
    items = process_transactions(lines)
    print_summary(items)
    export_to_json(items)
    print("expected tomatoes by check time: " + str(expected_use(2, config["orders_per_hour"], 1)) + " (2 per order x 3 orders/hour)")
    try:
        show_window(items, config)
    except tk.TclError:
        print("no display here, skipping the window")


if __name__ == "__main__":
    main()
