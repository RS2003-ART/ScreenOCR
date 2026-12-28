import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading, time, os, sys, traceback
from datetime import datetime
from PIL import Image, ImageTk
import mss
from rapidocr_onnxruntime import RapidOCR

APP_NAME = "屏幕文字识别"
HOTKEY_REGION = "F3"
HOTKEY_FULL = "F4"

class ScreenOCRApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("900x650")
        self.root.minsize(680, 480)
        self.root.configure(bg="#f4f6f8")
        self.ocr = None
        self.busy = False
        self.overlay = None
        self.start_xy = None
        self.rect = None
        self.preview_img = None
        self._build_ui()
        self.root.after(500, self.init_hotkeys)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="屏幕文字识别", font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")
        ttk.Label(top, text="本地 OCR · 无需百度/腾讯 API 密钥", foreground="#28744a").pack(side="left", padx=18)

        bar = ttk.Frame(self.root, padding=(12, 0, 12, 10))
        bar.pack(fill="x")
        self.region_btn = ttk.Button(bar, text="框选识别  F3", command=self.start_region)
        self.region_btn.pack(side="left", padx=(0, 8))
        self.full_btn = ttk.Button(bar, text="全屏识别  F4", command=self.fullscreen_ocr)
        self.full_btn.pack(side="left", padx=8)
        ttk.Button(bar, text="打开图片识别", command=self.open_image).pack(side="left", padx=8)
        ttk.Button(bar, text="复制文字", command=self.copy_text).pack(side="left", padx=8)
        ttk.Button(bar, text="保存文字", command=self.save_text).pack(side="left", padx=8)
        self.status = tk.StringVar(value="正在初始化本地 OCR 引擎…首次启动可能需要下载模型")
        ttk.Label(self.root, textvariable=self.status, padding=(14, 4)).pack(fill="x")

        pane = ttk.Panedwindow(self.root, orient="vertical")
        pane.pack(fill="both", expand=True, padx=12, pady=8)
        result_frame = ttk.Labelframe(pane, text="识别结果（可直接编辑、复制）", padding=8)
        self.text = tk.Text(result_frame, wrap="word", font=("Microsoft YaHei UI", 11), undo=True)
        scroll = ttk.Scrollbar(result_frame, command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        pane.add(result_frame, weight=3)

        preview_frame = ttk.Labelframe(pane, text="最近一次截图预览", padding=8)
        self.preview = ttk.Label(preview_frame, text="尚未截图", anchor="center")
        self.preview.pack(fill="both", expand=True)
        pane.add(preview_frame, weight=2)

        bottom = ttk.Frame(self.root, padding=(12, 0, 12, 10))
        bottom.pack(fill="x")
        ttk.Label(bottom, text="快捷键：F3 框选区域识别   F4 全屏识别   Esc 取消框选",
                  foreground="#555").pack(side="left")

    def init_hotkeys(self):
        try:
            import keyboard
            keyboard.add_hotkey("F3", lambda: self.root.after(0, self.start_region))
            keyboard.add_hotkey("F4", lambda: self.root.after(0, self.fullscreen_ocr))
            self.keyboard = keyboard
            self.status.set("OCR 引擎初始化中；快捷键已启用（F3 框选 / F4 全屏）")
        except Exception as e:
            self.status.set("快捷键未启用，请使用窗口按钮。原因：" + str(e))
        threading.Thread(target=self.load_engine, daemon=True).start()

    def load_engine(self):
        try:
            self.ocr = RapidOCR()
            self.root.after(0, lambda: self.status.set("就绪：F3 框选识别，F4 全屏识别。首次运行会准备本地模型。"))
        except Exception as e:
            msg = "OCR 引擎初始化失败：\n" + str(e) + "\n\n请检查依赖安装和首次模型下载。"
            self.root.after(0, lambda: self.status.set("OCR 引擎初始化失败"))
            self.root.after(0, lambda: messagebox.showerror("初始化失败", msg))

    def start_region(self):
        if self.busy or self.overlay is not None:
            return
        self.root.withdraw()
        self.root.after(250, self.show_overlay)

    def show_overlay(self):
        try:
            with mss.mss() as sct:
                mon = sct.monitors[0]
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
            self.overlay = tk.Toplevel(self.root)
            self.overlay.attributes("-fullscreen", True)
            self.overlay.attributes("-topmost", True)
            self.overlay.attributes("-alpha", 0.28)
            self.overlay.configure(bg="black", cursor="cross")
            self.overlay.bind("<Escape>", self.cancel_overlay)
            self.overlay.bind("<ButtonPress-1>", self.drag_start)
            self.overlay.bind("<B1-Motion>", self.drag_move)
            self.overlay.bind("<ButtonRelease-1>", self.drag_end)
            self.overlay.bind("<Button-3>", self.cancel_overlay)
            self.overlay_img = ImageTk.PhotoImage(img)
            self.canvas = tk.Canvas(self.overlay, highlightthickness=0, cursor="cross")
            self.canvas.pack(fill="both", expand=True)
            self.canvas.create_image(0, 0, image=self.overlay_img, anchor="nw")
            self.canvas.create_text(24, 24, text="拖动鼠标框选识别区域 · Enter 确认 · Esc 取消",
                                    fill="yellow", anchor="nw", font=("Microsoft YaHei UI", 16, "bold"))
            self.canvas.bind("<ButtonPress-1>", self.drag_start)
            self.canvas.bind("<B1-Motion>", self.drag_move)
            self.canvas.bind("<ButtonRelease-1>", self.drag_end)
            self.overlay.bind("<Return>", lambda e: self.drag_end(None))
            self.start_xy = None
        except Exception as e:
            self.overlay = None
            self.root.deiconify()
            messagebox.showerror("截图失败", str(e))

    def drag_start(self, event):
        self.start_xy = (event.x_root, event.y_root)
        if self.rect:
            self.canvas.delete(self.rect)
        x, y = event.x, event.y
        self.rect = self.canvas.create_rectangle(x, y, x, y, outline="#00ff66", width=3)

    def drag_move(self, event):
        if self.start_xy:
            x0, y0 = self.start_xy
            self.canvas.coords(self.rect, x0, y0, event.x_root, event.y_root)

    def drag_end(self, event):
        if not self.start_xy:
            return
        x0, y0 = self.start_xy
        if event is None:
            x1, y1 = self.canvas.winfo_pointerx(), self.canvas.winfo_pointery()
        else:
            x1, y1 = event.x_root, event.y_root
        left, top = min(x0, x1), min(y0, y1)
        width, height = abs(x1-x0), abs(y1-y0)
        self.close_overlay()
        if width < 5 or height < 5:
            self.root.deiconify()
            return
        self.root.after(250, lambda: self.capture_region(left, top, width, height))

    def cancel_overlay(self, event=None):
        self.close_overlay()
        self.root.deiconify()

    def close_overlay(self):
        if self.overlay is not None:
            try: self.overlay.destroy()
            except: pass
        self.overlay = None
        self.start_xy = None
        self.rect = None

    def capture_region(self, left, top, width, height):
        try:
            with mss.mss() as sct:
                shot = sct.grab({"left": left, "top": top, "width": width, "height": height})
                img = Image.frombytes("RGB", shot.size, shot.rgb)
            self.root.deiconify()
            self.process_image(img)
        except Exception as e:
            self.root.deiconify()
            messagebox.showerror("截图失败", str(e))

    def fullscreen_ocr(self):
        if self.busy: return
        self.root.withdraw()
        self.root.after(300, self.do_fullscreen_capture)

    def do_fullscreen_capture(self):
        try:
            with mss.mss() as sct:
                mon = sct.monitors[0]
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
            self.root.deiconify()
            self.process_image(img)
        except Exception as e:
            self.root.deiconify()
            messagebox.showerror("全屏截图失败", str(e))

    def open_image(self):
        path = filedialog.askopenfilename(filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.webp"), ("所有文件", "*.*")])
        if path:
            try: self.process_image(Image.open(path).convert("RGB"))
            except Exception as e: messagebox.showerror("打开图片失败", str(e))

    def process_image(self, img):
        if self.ocr is None:
            messagebox.showwarning("请稍候", "OCR 引擎仍在初始化，请稍后再试。")
            return
        if self.busy: return
        self.busy = True
        self.status.set("正在识别…")
        self.show_preview(img)
        threading.Thread(target=self._ocr_worker, args=(img.copy(),), daemon=True).start()

    def _ocr_worker(self, img):
        try:
            result, elapse = self.ocr(img)
            lines = []
            if result:
                for item in result:
                    if len(item) >= 2 and item[1]:
                        lines.append(str(item[1]))
            output = "\n".join(lines)
            self.root.after(0, lambda: self.finish_ocr(output, elapse))
        except Exception as e:
            err = str(e)
            self.root.after(0, lambda: self.finish_error(err))

    def finish_ocr(self, output, elapse):
        self.busy = False
        if output:
            self.text.delete("1.0", "end")
            self.text.insert("1.0", output)
            self.status.set(f"识别完成：{len(output)} 个字符")
        else:
            self.status.set("没有识别到文字。请尝试扩大截图区域、提高文字清晰度或更换图片。")
        self.root.lift()

    def finish_error(self, err):
        self.busy = False
        self.status.set("识别失败")
        messagebox.showerror("OCR 识别失败", err)

    def show_preview(self, img):
        img.thumbnail((820, 230))
        self.preview_img = ImageTk.PhotoImage(img)
        self.preview.configure(image=self.preview_img, text="")

    def copy_text(self):
        content = self.text.get("1.0", "end-1c")
        if content.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.status.set("识别文字已复制到剪贴板")
        else:
            self.status.set("当前没有可复制的识别结果")

    def save_text(self):
        content = self.text.get("1.0", "end-1c")
        if not content.strip():
            messagebox.showinfo("提示", "当前没有识别结果")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
            initialfile="OCR结果_"+datetime.now().strftime("%Y%m%d_%H%M%S")+".txt",
            filetypes=[("文本文件", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as f: f.write(content)
            self.status.set("已保存：" + path)

    def on_close(self):
        try:
            if hasattr(self, "keyboard"):
                self.keyboard.unhook_all_hotkeys()
        except: pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    try:
        style = ttk.Style()
        style.theme_use("vista")
    except: pass
    app = ScreenOCRApp(root)
    root.mainloop()
