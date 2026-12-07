"""PDF Görsel Editörü — Python 3.10+, PyMuPDF, Pillow, Tkinter."""
from __future__ import annotations

import io
import os
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

try:
    import pymupdf as fitz
    from PIL import Image, ImageTk, ImageOps
except ImportError as exc:
    raise SystemExit('Eksik kütüphane. Kurulum: python -m pip install pymupdf pillow') from exc


@dataclass
class Placement:
    name: str
    image: Image.Image
    stream: bytes
    x: float
    y: float
    w: float
    h: float

    @property
    def ratio(self):
        return self.image.width / self.image.height


def load_image(path):
    """EXIF yönünü düzelt, PNG saydamlığını koru, tam çözünürlükte sakla."""
    with Image.open(path) as source:
        if source.format not in ('PNG', 'JPEG'):
            raise ValueError('Yalnızca PNG ve JPEG dosyaları desteklenir.')
        orientation = source.getexif().get(274, 1)
        original_jpeg = source.format == 'JPEG' and source.mode == 'RGB' and orientation == 1
        fixed = ImageOps.exif_transpose(source)
        alpha = 'A' in fixed.getbands() or 'transparency' in fixed.info
        img = fixed.convert('RGBA' if alpha else 'RGB')
        if original_jpeg:
            data = Path(path).read_bytes()
        else:
            buf = io.BytesIO()
            img.save(buf, format='PNG')
            data = buf.getvalue()
    return img, data


def constrain(x, y, w, h, pw, ph, ratio=None):
    """Sayfa dışına taşmayı engelle. Tüm değerler PDF puanı cinsinden."""
    if not all(math.isfinite(v) for v in (x, y, w, h)) or w <= 0 or h <= 0:
        raise ValueError('Boyutlar pozitif ve tüm değerler sonlu sayı olmalıdır.')
    if ratio:
        h = w / ratio
    factor = min(1.0, pw / w, ph / h)
    if ratio:
        w, h = w * factor, h * factor
    else:
        w, h = min(w, pw), min(h, ph)
    return max(0, min(x, pw - w)), max(0, min(y, ph - h)), w, h


def export_pdf(source_bytes, password, placements, destination):
    """Orijinal sayfaları rasterleştirmeden yeni bir dosyaya görselleri ekle."""
    destination = Path(destination)
    fd, temp = tempfile.mkstemp(suffix='.pdf', dir=destination.parent)
    os.close(fd)
    try:
        with fitz.open(stream=source_bytes, filetype='pdf') as out:
            if out.needs_pass and not out.authenticate(password or ''):
                raise ValueError('PDF parolası geçersiz.')
            for index, items in placements.items():
                if not items:
                    continue
                page = out[index]
                rotation = page.rotation
                derotation = page.derotation_matrix
                # Kırpılmış ve döndürülmüş sayfalarda yazma dönüşümünün
                # doğru hesaplanması için ekleme sırasında dönüşü sıfırla.
                if rotation:
                    page.set_rotation(0)
                try:
                    for item in items:
                        rect = fitz.Rect(item.x, item.y, item.x + item.w, item.y + item.h) * derotation
                        page.insert_image(rect, stream=item.stream, rotate=rotation,
                                          keep_proportion=False, overlay=True)
                finally:
                    if rotation:
                        page.set_rotation(rotation)
            out.save(temp, garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        os.replace(temp, destination)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class Editor:
    MARGIN = 24
    HANDLE = 10

    def __init__(self, root):
        self.root = root
        root.title('PDF Görsel Editörü')
        root.geometry('1250x820')
        root.minsize(850, 550)
        self.doc = None
        self.source = None
        self.source_bytes = None
        self.password = ''
        self.placements = {}
        self.page_index = 0
        self.selected = None
        self.zoom = 1.0
        self.fit_mode = True
        self.dirty = False
        self.origin = (0, 0)
        self.drag = None
        self.bg_photo = None
        self.photos = []
        self.preview_cache = {}
        self.resize_job = None
        self.syncing = False
        self.lock = tk.BooleanVar(value=True)
        self.page_var = tk.StringVar(value='1')
        self.page_total = tk.StringVar(value='/ 0')
        self.zoom_var = tk.StringVar(value='100%')
        self.status = tk.StringVar(value='Başlamak için PDF açın.')
        self.file_var = tk.StringVar(value='PDF seçilmedi')
        self.fields = {key: tk.StringVar() for key in ('x', 'y', 'w', 'h')}
        self.build()
        self.root.protocol('WM_DELETE_WINDOW', self.close)

    def build(self):
        toolbar = ttk.Frame(self.root, padding=8)
        toolbar.pack(fill='x')
        self.buttons = []
        ttk.Button(toolbar, text='PDF aç', command=self.open_pdf).pack(side='left', padx=3)
        self.add_button(toolbar, 'Görsel ekle', self.add_images)
        self.add_button(toolbar, 'PDF olarak kaydet', self.save_pdf)
        ttk.Separator(toolbar, orient='vertical').pack(side='left', fill='y', padx=9)
        self.add_button(toolbar, '◀', lambda: self.change_page(-1))
        self.page_entry = ttk.Entry(toolbar, width=5, textvariable=self.page_var, justify='center')
        self.page_entry.pack(side='left', padx=(5, 2))
        self.page_entry.bind('<Return>', self.jump_page)
        ttk.Label(toolbar, textvariable=self.page_total).pack(side='left', padx=(0, 4))
        self.add_button(toolbar, '▶', lambda: self.change_page(1))
        self.add_button(toolbar, 'Git', self.jump_page)
        ttk.Separator(toolbar, orient='vertical').pack(side='left', fill='y', padx=9)
        self.add_button(toolbar, '−', lambda: self.change_zoom(1 / 1.25))
        ttk.Label(toolbar, textvariable=self.zoom_var, width=7, anchor='center').pack(side='left')
        self.add_button(toolbar, '+', lambda: self.change_zoom(1.25))
        self.add_button(toolbar, 'Sığdır', self.fit_page)
        ttk.Label(self.root, textvariable=self.file_var, padding=(12, 2)).pack(fill='x')
        body = ttk.Frame(self.root, padding=(8, 5, 8, 5))
        body.pack(fill='both', expand=True)
        panel = ttk.Frame(body, width=270, padding=(10, 5))
        panel.pack(side='right', fill='y')
        panel.pack_propagate(False)
        ttk.Label(panel, text='Bu sayfadaki görseller', font=('TkDefaultFont', 11, 'bold')).pack(anchor='w', pady=(0, 8))
        list_frame = ttk.Frame(panel)
        list_frame.pack(fill='x')
        self.image_list = tk.Listbox(list_frame, height=8, exportselection=False)
        self.image_list.pack(side='left', fill='both', expand=True)
        ls = ttk.Scrollbar(list_frame, command=self.image_list.yview)
        ls.pack(side='right', fill='y')
        self.image_list.configure(yscrollcommand=ls.set)
        self.image_list.bind('<<ListboxSelect>>', self.select_from_list)
        row = ttk.Frame(panel)
        row.pack(fill='x', pady=6)
        self.selection_buttons = []
        for title, callback in [('Öne al', lambda: self.reorder(1)), ('Arkaya al', lambda: self.reorder(-1)), ('Sil', self.delete_selected)]:
            btn = ttk.Button(row, text=title, command=callback, width=8)
            btn.pack(side='left', expand=True, fill='x', padx=1)
            self.selection_buttons.append(btn)
        ttk.Separator(panel).pack(fill='x', pady=10)
        ttk.Label(panel, text='Konum ve boyut (pt)', font=('TkDefaultFont', 11, 'bold')).pack(anchor='w', pady=(0, 7))
        self.entries = {}
        for key, label in [('x', 'X — soldan'), ('y', 'Y — üstten'), ('w', 'Genişlik'), ('h', 'Yükseklik')]:
            line = ttk.Frame(panel)
            line.pack(fill='x', pady=3)
            ttk.Label(line, text=label).pack(side='left')
            ent = ttk.Entry(line, width=11, textvariable=self.fields[key], justify='right')
            ent.pack(side='right')
            ent.bind('<Return>', lambda e, k=key: self.apply_fields(k))
            self.entries[key] = ent
        self.ratio_check = ttk.Checkbutton(panel, text='En-boy oranını koru', variable=self.lock)
        self.ratio_check.pack(anchor='w', pady=8)
        self.apply_btn = ttk.Button(panel, text='Değerleri uygula', command=self.apply_fields)
        self.apply_btn.pack(fill='x')
        ttk.Label(panel, text='1 cm ≈ 28,35 pt\n\nGörseli fareyle sürükleyin.\nMavi köşe tutamaçlarıyla boyutlandırın.\nCtrl + fare tekerleği: yakınlaştırma.\nDelete: seçili görseli sil.\n\nGörseller sayfa bazında saklanır.', wraplength=240, justify='left').pack(anchor='w', pady=18)
        canvas_frame = ttk.Frame(body)
        canvas_frame.pack(side='left', fill='both', expand=True)
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(canvas_frame, bg='#424852', highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        vs = ttk.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview)
        hs = ttk.Scrollbar(canvas_frame, orient='horizontal', command=self.canvas.xview)
        vs.grid(row=0, column=1, sticky='ns')
        hs.grid(row=1, column=0, sticky='ew')
        self.canvas.configure(xscrollcommand=hs.set, yscrollcommand=vs.set)
        self.canvas.bind('<Configure>', self.on_resize)
        self.canvas.bind('<Button-1>', self.mouse_down)
        self.canvas.bind('<B1-Motion>', self.mouse_move)
        self.canvas.bind('<ButtonRelease-1>', self.mouse_up)
        self.canvas.bind('<MouseWheel>', self.wheel)
        self.canvas.bind('<Button-4>', self.wheel)
        self.canvas.bind('<Button-5>', self.wheel)
        self.canvas.bind('<Delete>', lambda e: self.delete_selected())
        self.image_list.bind('<Delete>', lambda e: self.delete_selected())
        ttk.Label(self.root, textvariable=self.status, relief='sunken', padding=6).pack(fill='x', side='bottom')
        self.root.bind('<Control-o>', lambda e: self.open_pdf())
        self.root.bind('<Control-s>', lambda e: self.save_pdf())
        self.root.bind('<Control-i>', lambda e: self.add_images())
        self.update_controls()

    def add_button(self, parent, text, command):
        b = ttk.Button(parent, text=text, command=command)
        b.pack(side='left', padx=2)
        self.buttons.append(b)

    def items(self):
        return self.placements.setdefault(self.page_index, [])

    def current(self):
        items = self.items() if self.doc else []
        return items[self.selected] if self.selected is not None and 0 <= self.selected < len(items) else None

    def size(self):
        rect = self.doc[self.page_index].rect
        return rect.width, rect.height

    def update_controls(self):
        for b in self.buttons + [self.page_entry]:
            b.configure(state='normal' if self.doc else 'disabled')
        state = 'normal' if self.current() is not None else 'disabled'
        for b in self.selection_buttons + list(self.entries.values()) + [self.apply_btn, self.ratio_check]:
            b.configure(state=state)

    def confirm_discard(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel('Kaydedilmemiş değişiklikler', 'Değişiklikleri PDF olarak kaydetmek ister misiniz?')
        return False if answer is None else (self.save_pdf() if answer else True)

    def open_pdf(self):
        path = filedialog.askopenfilename(filetypes=[('PDF belgeleri', '*.pdf')])
        if not path or not self.confirm_discard():
            return
        new_doc = None
        try:
            data = Path(path).read_bytes()
            new_doc = fitz.open(stream=data, filetype='pdf')
            password = ''
            if new_doc.needs_pass:
                password = simpledialog.askstring('PDF parolası', 'Parola:', show='*', parent=self.root)
                if password is None:
                    new_doc.close()
                    return
                auth = new_doc.authenticate(password)
                if not auth:
                    raise ValueError('PDF parolası geçersiz.')
                if not new_doc.permissions & fitz.PDF_PERM_MODIFY and auth not in (4, 6):
                    raise ValueError('Bu PDF için düzenleme izni bulunmuyor.')
            if new_doc.page_count == 0:
                raise ValueError('PDF içinde sayfa yok.')
            new_doc[0].get_pixmap(matrix=fitz.Matrix(.3, .3), alpha=False)
        except Exception as exc:
            if new_doc is not None:
                new_doc.close()
            messagebox.showerror('PDF açılamadı', str(exc))
            return
        if self.doc:
            self.doc.close()
        self.doc, self.source, self.source_bytes, self.password = new_doc, Path(path), data, password
        self.placements = {}
        self.preview_cache.clear()
        self.page_index, self.selected, self.dirty = 0, None, False
        self.fit_mode = True
        self.file_var.set(str(self.source))
        self.status.set('PDF açıldı. Görsel ekle düğmesiyle başlayın.')
        self.show_page()

    def close(self):
        if self.confirm_discard():
            if self.doc:
                self.doc.close()
            self.root.destroy()

    def show_page(self):
        self.page_var.set(str(self.page_index + 1))
        self.page_total.set(f'/ {len(self.doc)}')
        self.selected = None
        self.drag = None
        self.refresh_list()
        if self.fit_mode:
            self.fit_page()
        else:
            self.render(reset_scroll=True)

    def change_page(self, step):
        if self.doc:
            self.goto(self.page_index + step)

    def goto(self, index):
        if not self.doc:
            return
        if 0 <= index < len(self.doc) and index != self.page_index:
            self.page_index = index
            self.show_page()
        self.page_var.set(str(self.page_index + 1))

    def jump_page(self, event=None):
        try:
            self.goto(int(self.page_var.get()) - 1)
        except ValueError:
            self.page_var.set(str(self.page_index + 1))

    def fit_page(self):
        if not self.doc:
            return
        self.fit_mode = True
        w, h = self.size()
        cw = max(100, self.canvas.winfo_width() - 2 * self.MARGIN)
        ch = max(100, self.canvas.winfo_height() - 2 * self.MARGIN)
        self.zoom = min(cw / w, ch / h, 4.0)
        self.render(reset_scroll=True)

    def change_zoom(self, factor):
        if self.doc:
            self.fit_mode = False
            self.zoom = max(.08, min(5.0, self.zoom * factor))
            self.render(reset_scroll=False)

    def wheel(self, event):
        up = getattr(event, 'num', None) == 4 or getattr(event, 'delta', 0) > 0
        if event.state & 0x4:
            self.change_zoom(1.25 if up else 1 / 1.25)
        else:
            self.canvas.yview_scroll(-3 if up else 3, 'units')
        return 'break'

    def on_resize(self, event):
        if not self.doc:
            return
        if self.resize_job:
            self.root.after_cancel(self.resize_job)
        self.resize_job = self.root.after(130, self.finish_resize)

    def finish_resize(self):
        self.resize_job = None
        if self.doc:
            if self.fit_mode:
                self.fit_page()
            else:
                self.render(reset_scroll=False)

    def render(self, reset_scroll=False):
        if not self.doc:
            return
        try:
            w, h = self.size()
            # Belleği aşırı büyük sayfalarda koru.
            self.zoom = min(self.zoom, math.sqrt(18_000_000 / (w * h)), 10000 / max(w, h))
            pix = self.doc[self.page_index].get_pixmap(matrix=fitz.Matrix(self.zoom, self.zoom), colorspace=fitz.csRGB, alpha=False)
            base = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
            self.bg_photo = ImageTk.PhotoImage(base)
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            self.origin = (max(self.MARGIN, (cw - pix.width) / 2), max(self.MARGIN, (ch - pix.height) / 2))
            ox, oy = self.origin
            self.canvas.delete('all')
            self.canvas.create_image(ox, oy, image=self.bg_photo, anchor='nw', tags='page')
            self.canvas.configure(scrollregion=(0, 0, max(cw, ox + pix.width + self.MARGIN), max(ch, oy + pix.height + self.MARGIN)))
            self.zoom_var.set(f'{self.zoom:.0%}')
            if reset_scroll:
                self.canvas.xview_moveto(0)
                self.canvas.yview_moveto(0)
            self.draw_overlays()
        except Exception as exc:
            messagebox.showerror('Ön izleme hatası', str(exc))

    def add_images(self):
        if not self.doc:
            return
        paths = filedialog.askopenfilenames(filetypes=[('Görseller', '*.jpg *.jpeg *.png'), ('PNG', '*.png'), ('JPEG', '*.jpg *.jpeg')])
        if not paths:
            return
        pw, ph = self.size()
        errors = []
        count = 0
        for path in paths:
            try:
                img, data = load_image(path)
                ratio = img.width / img.height
                w = min(pw * .4, ph * .4 * ratio)
                h = w / ratio
                offset = (len(self.items()) % 6) * 12
                x, y, w, h = constrain((pw - w) / 2 + offset, (ph - h) / 2 + offset, w, h, pw, ph, ratio)
                self.items().append(Placement(Path(path).name, img, data, x, y, w, h))
                count += 1
            except Exception as exc:
                errors.append(f'{Path(path).name}: {exc}')
        if count:
            self.selected = len(self.items()) - 1
            self.dirty = True
            self.refresh_list()
            self.draw_overlays()
            self.status.set(f'{count} görsel eklendi. Sürükleyerek yerleştirin.')
        if errors:
            messagebox.showwarning('Bazı görseller açılamadı', '\n'.join(errors))

    def refresh_list(self):
        self.syncing = True
        self.image_list.delete(0, 'end')
        if self.doc:
            for i, item in enumerate(self.items()):
                self.image_list.insert('end', f'{i + 1}. {item.name}')
        self.sync_selection()
        self.syncing = False

    def sync_selection(self):
        self.image_list.selection_clear(0, 'end')
        if self.selected is not None:
            self.image_list.selection_set(self.selected)
            self.image_list.see(self.selected)
        self.sync_fields()
        self.update_controls()

    def sync_fields(self):
        item = self.current()
        for key, var in self.fields.items():
            var.set(f'{getattr(item, key):.2f}' if item else '')

    def select_from_list(self, event):
        if self.syncing:
            return
        selection = self.image_list.curselection()
        new = selection[0] if selection else None
        if new != self.selected:
            self.selected = new
            self.sync_fields()
            self.update_controls()
            self.draw_overlays()

    def screen_rect(self, item):
        ox, oy = self.origin
        z = self.zoom
        return ox + item.x * z, oy + item.y * z, ox + (item.x + item.w) * z, oy + (item.y + item.h) * z

    def draw_overlays(self):
        self.canvas.delete('overlay')
        self.photos = []
        if not self.doc:
            return
        next_cache = {}
        for item in self.items():
            x1, y1, x2, y2 = self.screen_rect(item)
            size = (max(1, round(x2 - x1)), max(1, round(y2 - y1)))
            key = (id(item), size)
            photo = self.preview_cache.get(key)
            if photo is None:
                image = item.image.resize(size, Image.Resampling.BILINEAR if self.drag else Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(image)
            next_cache[key] = photo
            self.photos.append(photo)
            self.canvas.create_image(x1, y1, anchor='nw', image=photo, tags='overlay')
        self.preview_cache = next_cache
        item = self.current()
        if item:
            x1, y1, x2, y2 = self.screen_rect(item)
            self.canvas.create_rectangle(x1, y1, x2, y2, outline='#168bff', width=2, tags='overlay')
            s = self.HANDLE / 2
            for x, y in [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]:
                self.canvas.create_rectangle(x-s, y-s, x+s, y+s, fill='#168bff', outline='white', tags='overlay')

    def mouse_down(self, event):
        if not self.doc:
            return
        self.canvas.focus_set()
        px, py = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        item = self.current()
        if item:
            x1, y1, x2, y2 = self.screen_rect(item)
            for corner, (cx, cy) in zip(('nw', 'ne', 'sw', 'se'), ((x1,y1),(x2,y1),(x1,y2),(x2,y2))):
                if abs(px-cx) <= self.HANDLE and abs(py-cy) <= self.HANDLE:
                    self.drag = (corner, px, py, item.x, item.y, item.w, item.h)
                    return
        self.selected = None
        for i in range(len(self.items()) - 1, -1, -1):
            candidate = self.items()[i]
            x1, y1, x2, y2 = self.screen_rect(candidate)
            if x1 <= px <= x2 and y1 <= py <= y2:
                self.selected = i
                self.drag = ('move', px, py, candidate.x, candidate.y, candidate.w, candidate.h)
                break
        self.sync_selection()
        self.draw_overlays()

    def mouse_move(self, event):
        item = self.current()
        if not self.drag or not item:
            return
        mode, start_x, start_y, x, y, w, h = self.drag
        dx = (self.canvas.canvasx(event.x) - start_x) / self.zoom
        dy = (self.canvas.canvasy(event.y) - start_y) / self.zoom
        pw, ph = self.size()
        if mode == 'move':
            nx, ny, nw, nh = constrain(x+dx, y+dy, w, h, pw, ph)
        else:
            left, top = 'w' in mode, 'n' in mode
            ax, ay = (x+w if left else x), (y+h if top else y)
            maxw, maxh = (ax if left else pw-ax), (ay if top else ph-ay)
            raww, rawh = w + (-dx if left else dx), h + (-dy if top else dy)
            if self.lock.get():
                ratio = item.ratio
                # Fare hareketinin en baskın yönünü kullan; karşı köşe sabit kalır.
                target = raww if abs(dx) >= abs(dy)*ratio else rawh*ratio
                upper = min(maxw, maxh*ratio)
                nw = min(upper, max(min(4, upper), target))
                nh = nw / ratio
            else:
                nw = min(maxw, max(min(4, maxw), raww))
                nh = min(maxh, max(min(4, maxh), rawh))
            nx, ny = (ax-nw if left else ax), (ay-nh if top else ay)
        if (nx,ny,nw,nh) != (item.x,item.y,item.w,item.h):
            item.x, item.y, item.w, item.h = nx, ny, nw, nh
            self.dirty = True
            self.sync_fields()
            self.draw_overlays()

    def mouse_up(self, event):
        was_resize = self.drag and self.drag[0] != 'move'
        self.drag = None
        if was_resize:
            self.preview_cache.clear()
            self.draw_overlays()

    def apply_fields(self, key=None):
        item = self.current()
        if not item:
            return
        try:
            x,y,w,h = (float(self.fields[k].get().replace(',', '.')) for k in ('x','y','w','h'))
            ratio = item.ratio if self.lock.get() else None
            if ratio and (key == 'h' or (key is None and abs(w-item.w) < .02 and abs(h-item.h) >= .02)):
                w = h*ratio
            item.x,item.y,item.w,item.h = constrain(x,y,w,h,*self.size(),ratio)
        except (ValueError, OverflowError) as exc:
            messagebox.showerror('Geçersiz değer', f'Konum ve boyutları sayı olarak girin.\n{exc}')
            self.sync_fields()
            return
        self.dirty = True
        self.sync_fields()
        self.draw_overlays()

    def reorder(self, direction):
        if not self.current():
            return
        i = self.selected
        j = i + direction
        items = self.items()
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            self.selected = j
            self.dirty = True
            self.refresh_list()
            self.draw_overlays()

    def delete_selected(self):
        if self.current():
            self.items().pop(self.selected)
            self.selected = None
            self.dirty = True
            self.refresh_list()
            self.draw_overlays()
        return 'break'

    def save_pdf(self):
        if not self.doc:
            return False
        path = filedialog.asksaveasfilename(defaultextension='.pdf', filetypes=[('PDF belgeleri', '*.pdf')], initialdir=str(self.source.parent), initialfile=self.source.stem + '_duzenlenmis.pdf')
        if not path:
            return False
        try:
            dest = Path(path)
            if dest.resolve() == self.source.resolve() or (dest.exists() and os.path.samefile(dest, self.source)):
                messagebox.showwarning('Orijinal PDF korunuyor', 'Lütfen farklı bir dosya adı seçin.')
                return False
            export_pdf(self.source_bytes, self.password, self.placements, dest)
        except Exception as exc:
            messagebox.showerror('PDF kaydedilemedi', str(exc))
            return False
        self.dirty = False
        self.status.set(f'Kaydedildi: {path}')
        messagebox.showinfo('PDF kaydedildi', f'Yeni PDF oluşturuldu:\n{path}\n\nOrijinal PDF değiştirilmedi.')
        return True


def main():
    root = tk.Tk()
    Editor(root)
    root.mainloop()


if __name__ == '__main__':
    main()
