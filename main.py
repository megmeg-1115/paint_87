# main.py（修正版）
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox
from PIL import Image, ImageTk, ImageDraw
import copy
import os

APP_W, APP_H = 900, 700
CANVAS_SIZE = 640  # 描画領域は正方形

class UndoStack:
    def __init__(self, limit=20):
        self.limit = limit
        self.stack = []
        self.redo_stack = []

    def push(self, state):
        self.stack.append(copy.deepcopy(state))
        if len(self.stack) > self.limit:
            self.stack.pop(0)
        self.redo_stack.clear()

    def can_undo(self):
        return len(self.stack) > 1

    def can_redo(self):
        return len(self.redo_stack) > 0

    def undo(self):
        if self.can_undo():
            top = self.stack.pop()
            self.redo_stack.append(top)
            return copy.deepcopy(self.stack[-1])
        return None

    def redo(self):
        if self.can_redo():
            state = self.redo_stack.pop()
            self.stack.append(copy.deepcopy(state))
            return copy.deepcopy(state)
        return None

class DotBoard:
    def __init__(self, cols=32, rows=32, bg="#ffffff"):
        self.cols = cols
        self.rows = rows
        self.bg = bg
        self.data = [[bg for _ in range(cols)] for _ in range(rows)]

    def clone(self):
        c = DotBoard(self.cols, self.rows, self.bg)
        c.data = copy.deepcopy(self.data)
        return c

class DotCanvas:
    def __init__(self, canvas: tk.Canvas, grid_size=32, show_grid=True):
        self.canvas = canvas
        self.board = DotBoard(grid_size, grid_size, "#ffffff")
        self.show_grid = show_grid
        self.cell = CANVAS_SIZE // grid_size
        self.current_color = "#000000"
        self.tool = "brush"  # brush | eraser | picker
        self.is_dragging = False
        self.undo = UndoStack()
        self.undo.push(self.board.clone())

        self.canvas.bind("<Button-1>", self.on_down)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_up)
        self.canvas.bind("<Motion>", self.update_status_tip)

        self.render_all()

    def set_tool(self, tool):
        self.tool = tool

    def set_color(self, color):
        self.current_color = color

    def set_grid(self, n):
        n = int(n)
        self.board = DotBoard(n, n, "#ffffff")
        self.cell = CANVAS_SIZE // n
        self.undo = UndoStack()
        self.undo.push(self.board.clone())
        self.is_dragging = False
        self.render_all()

    def clear(self):
        self.board = DotBoard(self.board.cols, self.board.rows, "#ffffff")
        self.undo = UndoStack()
        self.undo.push(self.board.clone())
        self.is_dragging = False
        self.render_all()

    def load_image(self, path):
        try:
            img = Image.open(path).convert("RGBA")
        except Exception as e:
            messagebox.showerror("読み込みエラー", str(e))
            return
        img = img.resize((self.board.cols, self.board.rows), Image.NEAREST)
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img).convert("RGB")
        for y in range(self.board.rows):
            for x in range(self.board.cols):
                r, g, b = img.getpixel((x, y))
                self.board.data[y][x] = f"#{r:02x}{g:02x}{b:02x}"
        self.undo.push(self.board.clone())
        self.render_all()

    def save_image(self, path):
        img = Image.new("RGB", (self.board.cols, self.board.rows), (255, 255, 255))
        for y in range(self.board.rows):
            for x in range(self.board.cols):
                col = self.board.data[y][x]
                img.putpixel((x, y), tuple(int(col[i:i+2], 16) for i in (1, 3, 5)))
        scale = CANVAS_SIZE // self.board.cols
        if scale < 1: scale = 1
        img = img.resize((self.board.cols * scale, self.board.rows * scale), Image.NEAREST)
        try:
            img.save(path)
        except Exception as e:
            messagebox.showerror("保存エラー", str(e))

    def paint_cell(self, x, y, color):
        if 0 <= x < self.board.cols and 0 <= y < self.board.rows:
            self.board.data[y][x] = color

    def xy_to_cell(self, ev):
        x = ev.x - (self.canvas.winfo_width() - CANVAS_SIZE)//2
        y = ev.y - (self.canvas.winfo_height() - CANVAS_SIZE)//2
        if 0 <= x < CANVAS_SIZE and 0 <= y < CANVAS_SIZE:
            cx = x // self.cell
            cy = y // self.cell
            return int(cx), int(cy)
        return None

    def on_down(self, ev):
        pos = self.xy_to_cell(ev)
        if pos is None:
            return
        x, y = pos
        if self.tool == "picker":
            self.current_color = self.board.data[y][x]
        elif self.tool == "eraser":
            self.paint_cell(x, y, "#ffffff")
        else:
            self.paint_cell(x, y, self.current_color)
        self.is_dragging = True
        self.undo.push(self.board.clone())
        self.render_cells([(x, y)])

    def on_drag(self, ev):
        if not self.is_dragging:
            return
        pos = self.xy_to_cell(ev)
        if pos is None:
            return
        x, y = pos
        if self.tool == "eraser":
            self.paint_cell(x, y, "#ffffff")
        elif self.tool == "picker":
            self.current_color = self.board.data[y][x]
        else:
            self.paint_cell(x, y, self.current_color)
        self.render_cells([(x, y)])

    def on_up(self, ev):
        self.is_dragging = False

    def render_all(self):
        self.canvas.delete("all")
        ox = (self.canvas.winfo_width() - CANVAS_SIZE)//2
        oy = (self.canvas.winfo_height() - CANVAS_SIZE)//2
        self.canvas.create_rectangle(ox, oy, ox+CANVAS_SIZE, oy+CANVAS_SIZE, fill="#ffffff", outline="")
        for y in range(self.board.rows):
            for x in range(self.board.cols):
                c = self.board.data[y][x]
                x0 = ox + x*self.cell
                y0 = oy + y*self.cell
                x1 = x0 + self.cell
                y1 = y0 + self.cell
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=c, outline="")
        if self.show_grid and self.cell >= 8:
            for i in range(self.board.cols+1):
                x = ox + i*self.cell
                self.canvas.create_line(x, oy, x, oy+CANVAS_SIZE, fill="#cccccc")
            for j in range(self.board.rows+1):
                y = oy + j*self.cell
                self.canvas.create_line(ox, y, ox+CANVAS_SIZE, y, fill="#cccccc")

    def render_cells(self, cells):
        ox = (self.canvas.winfo_width() - CANVAS_SIZE)//2
        oy = (self.canvas.winfo_height() - CANVAS_SIZE)//2
        for (x, y) in cells:
            x0 = ox + x*self.cell
            y0 = oy + y*self.cell
            x1 = x0 + self.cell
            y1 = y0 + self.cell
            self.canvas.create_rectangle(x0, y0, x1, y1, fill=self.board.data[y][x], outline="")
            if self.show_grid and self.cell >= 8:
                self.canvas.create_rectangle(x0, y0, x1, y1, outline="#cccccc")

    def update_status_tip(self, ev):
        pass

    def undo_action(self):
        st = self.undo.undo()
        if st:
            self.board = st.clone()
            self.render_all()

    def redo_action(self):
        st = self.undo.redo()
        if st:
            self.board = st.clone()
            self.render_all()

class PaintCanvas:
    def __init__(self, canvas: tk.Canvas):
        self.canvas = canvas
        self.current_color = "#000000"
        self.brush = 8
        self.tool = "brush"  # brush | eraser | picker
        self.img = Image.new("RGB", (CANVAS_SIZE, CANVAS_SIZE), (255, 255, 255))
        self.draw = ImageDraw.Draw(self.img)
        self.photo = ImageTk.PhotoImage(self.img)
        self.img_id = None
        self.last = None
        self.undo = UndoStack()
        self.push_snapshot()

        self.canvas.bind("<Button-1>", self.on_down)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_up)

        self.render_all()

    def push_snapshot(self):
        self.undo.push(self.img.copy())

    def set_color(self, color):
        self.current_color = color

    def set_brush(self, size):
        self.brush = int(size)

    def set_tool(self, tool):
        self.tool = tool

    def clear(self):
        self.img.paste((255, 255, 255), [0,0,self.img.width, self.img.height])
        self.draw = ImageDraw.Draw(self.img)
        self.push_snapshot()
        self.render_all()

    def load_image(self, path):
        try:
            src = Image.open(path).convert("RGB")
        except Exception as e:
            messagebox.showerror("読み込みエラー", str(e))
            return
        src = src.resize((CANVAS_SIZE, CANVAS_SIZE), Image.LANCZOS)
        self.img.paste(src)
        self.draw = ImageDraw.Draw(self.img)
        self.push_snapshot()
        self.render_all()

    def save_image(self, path):
        try:
            self.img.save(path)
        except Exception as e:
            messagebox.showerror("保存エラー", str(e))

    def on_down(self, ev):
        x, y = self.to_local(ev)
        if not self.in_bounds(x, y): return
        if self.tool == "picker":
            r, g, b = self.img.getpixel((x, y))
            self.current_color = f"#{r:02x}{g:02x}{b:02x}"
        else:
            self.push_snapshot()
            self.last = (x, y)
            self.paint_to(x, y)
            # ★ 一筆目も即表示
            self.render_all()

    def on_drag(self, ev):
        x, y = self.to_local(ev)
        if not self.in_bounds(x, y): return
        if self.tool == "picker":
            return
        if self.last is None:
            self.last = (x, y)
        self.paint_line(self.last, (x, y))
        self.last = (x, y)
        self.render_all()

    def on_up(self, ev):
        self.last = None

    def paint_to(self, x, y):
        col = (255,255,255) if self.tool == "eraser" else self.hex_to_rgb(self.current_color)
        r = self.brush//2
        self.draw.ellipse((x-r, y-r, x+r, y+r), fill=col)

    def paint_line(self, p0, p1):
        col = (255,255,255) if self.tool == "eraser" else self.hex_to_rgb(self.current_color)
        self.draw.line([p0, p1], fill=col, width=self.brush, joint="curve")

    def render_all(self):
        ox = (self.canvas.winfo_width() - CANVAS_SIZE)//2
        oy = (self.canvas.winfo_height() - CANVAS_SIZE)//2
        self.photo = ImageTk.PhotoImage(self.img)
        if self.img_id is None:
            self.img_id = self.canvas.create_image(ox, oy, anchor="nw", image=self.photo)
        else:
            self.canvas.coords(self.img_id, ox, oy)
            self.canvas.itemconfig(self.img_id, image=self.photo)
        self.canvas.create_rectangle(ox, oy, ox+CANVAS_SIZE, oy+CANVAS_SIZE, outline="#cccccc")

    def to_local(self, ev):
        ox = (self.canvas.winfo_width() - CANVAS_SIZE)//2
        oy = (self.canvas.winfo_height() - CANVAS_SIZE)//2
        return ev.x - ox, ev.y - oy

    def in_bounds(self, x, y):
        return 0 <= x < CANVAS_SIZE and 0 <= y < CANVAS_SIZE

    def hex_to_rgb(self, s):
        return tuple(int(s[i:i+2], 16) for i in (1,3,5))

    def undo_action(self):
        st = self.undo.undo()
        if st:
            self.img = st.copy()
            self.draw = ImageDraw.Draw(self.img)
            self.render_all()

    def redo_action(self):
        st = self.undo.redo()
        if st:
            self.img = st.copy()
            self.draw = ImageDraw.Draw(self.img)
            self.render_all()

class App:
    def __init__(self, root):
        root.title("お絵かきドット & キャンバス")
        root.geometry(f"{APP_W}x{APP_H}")
        root.minsize(800, 600)

        self.mode = tk.StringVar(value="dot")  # dot | paint
        self.current_color = "#000000"

        self.sidebar = tk.Frame(root, width=240, bg="#f6f7fb")
        self.sidebar.pack(side="left", fill="y")
        self.main = tk.Frame(root, bg="#e9ecf1")
        self.main.pack(side="right", fill="both", expand=True)

        self.canvas = tk.Canvas(self.main, bg="#ffffff")
        self.canvas.pack(fill="both", expand=True, padx=10, pady=10)
        self.canvas.update_idletasks()

        self.dot = DotCanvas(self.canvas, grid_size=32, show_grid=True)
        self.paint = None  # 遅延生成

        self.build_sidebar()
        self.main.bind("<Configure>", self.on_resize)

    def build_sidebar(self):
        pad = 8

        tk.Label(self.sidebar, text="モード", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        mframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        mframe.pack(fill="x", padx=pad)
        ttk.Radiobutton(mframe, text="ドット絵", variable=self.mode, value="dot", command=self.switch_mode).pack(side="left")
        ttk.Radiobutton(mframe, text="フリーハンド", variable=self.mode, value="paint", command=self.switch_mode).pack(side="left")

        tk.Label(self.sidebar, text="色", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        cframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        cframe.pack(fill="x", padx=pad)
        self.color_btn = tk.Button(cframe, text="色を選ぶ", command=self.choose_color)
        self.color_btn.pack(side="left")
        self.preview = tk.Canvas(cframe, width=28, height=20, bd=1, relief="sunken")
        self.preview.pack(side="left", padx=6)
        self.update_preview()

        tk.Label(self.sidebar, text="ツール", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        self.tool = tk.StringVar(value="brush")
        tframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        tframe.pack(fill="x", padx=pad)
        ttk.Radiobutton(tframe, text="ブラシ", value="brush", variable=self.tool, command=self.update_tool).pack(anchor="w")
        ttk.Radiobutton(tframe, text="消しゴム", value="eraser", variable=self.tool, command=self.update_tool).pack(anchor="w")
        ttk.Radiobutton(tframe, text="スポイト", value="picker", variable=self.tool, command=self.update_tool).pack(anchor="w")

        self.brush_var = tk.IntVar(value=8)
        tk.Label(self.sidebar, text="ブラシ太さ（フリーハンド）", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        ttk.Spinbox(self.sidebar, from_=1, to=64, textvariable=self.brush_var, command=self.update_brush, width=8).pack(anchor="w", padx=pad)

        tk.Label(self.sidebar, text="グリッド（ドット絵）", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        gframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        gframe.pack(fill="x", padx=pad)
        self.grid_var = tk.StringVar(value="32")
        ttk.Combobox(gframe, width=6, textvariable=self.grid_var, values=["16","24","32","48","64"]).pack(side="left")
        tk.Button(gframe, text="変更", command=self.apply_grid).pack(side="left", padx=6)
        self.grid_chk = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sidebar, text="グリッド線を表示", variable=self.grid_chk, bg="#f6f7fb", command=self.toggle_grid).pack(anchor="w", padx=pad, pady=(2,6))

        tk.Label(self.sidebar, text="操作", bg="#f6f7fb", anchor="w").pack(fill="x", padx=pad, pady=(12,2))
        oframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        oframe.pack(fill="x", padx=pad)
        tk.Button(oframe, text="新規(白紙)", command=self.action_clear, width=10).pack(side="left")
        tk.Button(oframe, text="元に戻す", command=self.action_undo).pack(side="left", padx=4)
        tk.Button(oframe, text="やり直し", command=self.action_redo).pack(side="left")

        sframe = tk.Frame(self.sidebar, bg="#f6f7fb")
        sframe.pack(fill="x", padx=pad, pady=(6,0))
        tk.Button(sframe, text="画像を保存", command=self.action_save, width=12).pack(side="left")
        tk.Button(sframe, text="画像を読み込み", command=self.action_load).pack(side="left", padx=6)

        tk.Label(self.sidebar, text="", bg="#f6f7fb").pack(fill="x", expand=True)

        hint = tk.Label(self.sidebar, text="ヒント：\n・スポイトはクリックで色取得\n・ドット絵の保存は拡大PNG\n・読み込みで縮小して取り込み", bg="#f6f7fb", justify="left", fg="#666")
        hint.pack(fill="x", padx=pad, pady=6)

    def on_resize(self, _):
        if self.mode.get() == "dot":
            self.dot.render_all()
        elif self.paint:
            self.paint.render_all()

    def switch_mode(self):
        self.canvas.delete("all")
        if self.mode.get() == "dot":
            if not hasattr(self, "dot") or self.dot is None:
                self.dot = DotCanvas(self.canvas, grid_size=32, show_grid=True)
            else:
                self.dot.render_all()
        else:
            if not self.paint:
                self.paint = PaintCanvas(self.canvas)
                self.paint.set_color(self.current_color)
                self.paint.set_brush(self.brush_var.get())
            else:
                self.paint.render_all()
        self.update_tool()
        self.canvas.focus_set()  # ← フォーカス戻す

    def choose_color(self):
        c = colorchooser.askcolor(initialcolor=self.current_color)[1]
        if c:
            self.current_color = c
            self.update_preview()
            if self.mode.get() == "dot":
                self.dot.set_color(c)
            else:
                if not self.paint: self.paint = PaintCanvas(self.canvas)
                self.paint.set_color(c)
        self.canvas.focus_set()  # ← フォーカス戻す

    def update_preview(self):
        self.preview.delete("all")
        self.preview.create_rectangle(2,2,26,18, fill=self.current_color, outline="#444")

    def update_tool(self):
        t = self.tool.get()
        if self.mode.get() == "dot":
            self.dot.set_tool(t)
            self.dot.set_color(self.current_color)
        else:
            if not self.paint: self.paint = PaintCanvas(self.canvas)
            self.paint.set_tool(t)
            self.paint.set_color(self.current_color)
            self.paint.set_brush(self.brush_var.get())

    def update_brush(self):
        if self.paint:
            self.paint.set_brush(self.brush_var.get())
        self.canvas.focus_set()  # ←

    def apply_grid(self):
        try:
            n = int(self.grid_var.get())
            if n <= 0 or n > 128: raise ValueError
        except:
            messagebox.showwarning("入力エラー", "1〜128の整数で指定してください。")
            return
        self.dot.set_grid(n)
        self.dot.show_grid = self.grid_chk.get()
        self.dot.render_all()
        self.canvas.focus_set()  # ←

    def toggle_grid(self):
        self.dot.show_grid = self.grid_chk.get()
        self.dot.render_all()
        self.canvas.focus_set()  # ←

    def action_clear(self):
        if self.mode.get() == "dot":
            self.dot.clear()
        else:
            if not self.paint: self.paint = PaintCanvas(self.canvas)
            self.paint.clear()
        self.canvas.focus_set()  # ←

    def action_undo(self):
        if self.mode.get() == "dot":
            self.dot.undo_action()
        else:
            if self.paint: self.paint.undo_action()
        self.canvas.focus_set()  # ←

    def action_redo(self):
        if self.mode.get() == "dot":
            self.dot.redo_action()
        else:
            if self.paint: self.paint.redo_action()
        self.canvas.focus_set()  # ←

    def action_save(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG画像", "*.png")],
            initialfile="drawing.png"
        )
        if not path:
            self.canvas.focus_set(); return
        if self.mode.get() == "dot":
            self.dot.save_image(path)
        else:
            if not self.paint: self.paint = PaintCanvas(self.canvas)
            self.paint.save_image(path)
        messagebox.showinfo("保存", f"保存しました：\n{os.path.basename(path)}")
        self.canvas.focus_set()  # ←

    def action_load(self):
        path = filedialog.askopenfilename(filetypes=[("画像ファイル", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not path:
            self.canvas.focus_set(); return
        if self.mode.get() == "dot":
            self.dot.load_image(path)
        else:
            if not self.paint: self.paint = PaintCanvas(self.canvas)
            self.paint.load_image(path)
        self.canvas.focus_set()  # ←

def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
