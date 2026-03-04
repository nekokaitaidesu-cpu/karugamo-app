"""
カルガモ親子 デスクトップマスコット (karugamo.pyw)
機能:
  - タスクバーの上をちょこちょこ歩くカルガモの親子
  - 親ガモと子ガモの描き分け
  - ドラッグ＆ドロップで反応
  - 右クリックメニューで増減
"""

import tkinter as tk
import math
import random
import ctypes
from ctypes import wintypes
import threading

# ── DPI Awareness ──
try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

# ── Win32 定数 ──
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
ABM_GETTASKBARPOS = 5

user32 = ctypes.windll.user32
shell32 = ctypes.windll.shell32


def get_taskbar_rect():
    """タスクバーの位置とサイズを取得"""

    class APPBARDATA(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.c_uint),
            ("hWnd", ctypes.c_void_p),
            ("uCallbackMessage", ctypes.c_uint),
            ("uEdge", ctypes.c_uint),
            ("rc", wintypes.RECT),
            ("lParam", ctypes.c_long),
        ]

    abd = APPBARDATA()
    abd.cbSize = ctypes.sizeof(APPBARDATA)
    shell32.SHAppBarMessage(ABM_GETTASKBARPOS, ctypes.byref(abd))
    return abd.rc.left, abd.rc.top, abd.rc.right, abd.rc.bottom


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  カルガモ クラス
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class Karugamo:
    # 親ガモと子ガモの設定
    # 親
    PARENT_SIZE_SCALE = 1.0
    PARENT_COLOR_BODY = "#A08060"  # 茶色
    PARENT_COLOR_BELLY = "#D0C0A0"  # 薄茶（腹）
    PARENT_COLOR_HEAD = "#A08060"  # 茶色
    PARENT_COLOR_BEAK = "#202020"  # くちばし（黒っぽい）
    PARENT_COLOR_BEAK_TIP = "#FFCC00"  # くちばしの先（黄色）
    PARENT_COLOR_LEG = "#FF8800"  # オレンジ
    PARENT_COLOR_WING = "#705030"  # 濃い茶色（翼）

    # 子
    CHILD_SIZE_SCALE = 0.6
    CHILD_COLOR_BODY = "#FFEebb"  #  黄色っぽいふわふわ
    CHILD_COLOR_BELLY = "#FFF8E0"  #  薄い黄色
    CHILD_COLOR_HEAD = "#FFEebb"  #  黄色
    CHILD_COLOR_BEAK = "#443322"  #  こげ茶
    CHILD_COLOR_LEG = "#FFAA55"  #  薄いオレンジ
    CHILD_COLOR_WING = "#EEDD99"  #  体より少し濃い黄色

    GRAVITY = 0.4
    MAX_FALL_SPEED = 7

    def __init__(self, canvas, ground_y, x=None, is_parent=False):
        self.canvas = canvas
        self.ground_y = ground_y
        self.x = x if x is not None else random.randint(100, 800)
        self.y = ground_y
        self.is_parent = is_parent

        # サイズ設定
        self.scale = self.PARENT_SIZE_SCALE if is_parent else self.CHILD_SIZE_SCALE
        self.body_w = 26 * self.scale
        self.body_h = 18 * self.scale
        self.head_r = 12 * self.scale

        # 色設定
        if is_parent:
            self.col_body = self.PARENT_COLOR_BODY
            self.col_belly = self.PARENT_COLOR_BELLY
            self.col_head = self.PARENT_COLOR_HEAD
            self.col_beak = self.PARENT_COLOR_BEAK
            self.col_leg = self.PARENT_COLOR_LEG
            self.col_wing = self.PARENT_COLOR_WING
        else:
            self.col_body = self.CHILD_COLOR_BODY
            self.col_belly = self.CHILD_COLOR_BELLY
            self.col_head = self.CHILD_COLOR_HEAD
            self.col_beak = self.CHILD_COLOR_BEAK
            self.col_leg = self.CHILD_COLOR_LEG
            self.col_wing = self.CHILD_COLOR_WING

        # 物理
        self.vy = 0
        self.is_on_ground = True
        self.is_dragging = False

        # 状態
        self.direction = random.choice([-1, 1])
        # 親は少しゆっくり、子は一生懸命ついていくイメージ（速さはランダム）
        base_speed = 1.5 if is_parent else 1.8
        self.speed = random.uniform(base_speed - 0.5, base_speed + 0.5)

        self.state = "walk"
        self.state_timer = 0
        self.frame = 0

        # アニメーション用フェーズ
        self.anim_phase = random.random() * 10
        self.wing_phase = 0.0
        self.items = []

    # ── 状態遷移 ──
    def set_next_state(self):
        r = random.random()
        if r < 0.60:
            self.state = "walk"
            self.state_timer = random.randint(60, 200)
            if random.random() < 0.3:
                self.direction *= -1
        elif r < 0.85:
            self.state = "idle"  # 立ち止まる
            self.state_timer = random.randint(40, 100)
        elif r < 0.95:
            self.state = "groom"  # 羽づくろい
            self.state_timer = random.randint(40, 80)
        else:
            self.state = "sleep"  # 座って寝る
            self.state_timer = random.randint(100, 200)

    def start_drag(self):
        self.is_dragging = True
        self.is_on_ground = False
        self.vy = 0
        self.state = "drag"

    def end_drag(self):
        self.is_dragging = False
        self.state = "falling"
        self.vy = 0

    # ── 更新 ──
    def update(self, screen_w):
        self.frame += 1

        # ドラッグ中
        if self.is_dragging:
            self.anim_phase += 0.8
            self.wing_phase += 0.8  # バタバタ
            return

        # 落下中
        if not self.is_on_ground:
            self.vy += self.GRAVITY
            if self.vy > self.MAX_FALL_SPEED:
                self.vy = self.MAX_FALL_SPEED
            self.y += self.vy

            self.anim_phase += 0.5
            self.wing_phase += 0.5

            if self.y >= self.ground_y:
                self.y = self.ground_y
                self.vy = 0
                self.is_on_ground = True
                self.state = "idle"
                self.state_timer = 30
                self.anim_phase = 0
            return

        # 通常行動
        self.state_timer -= 1
        if self.state_timer <= 0:
            self.set_next_state()

        if self.state == "walk":
            self.x += self.direction * self.speed
            self.anim_phase += 0.25
            self.wing_phase = 0  # 歩くときは羽は閉じる

            # 画面端での折り返し
            if self.x < 30:
                self.x = 30
                self.direction = 1
            elif self.x > screen_w - 30:
                self.x = screen_w - 30
                self.direction = -1

        elif self.state == "idle":
            self.anim_phase += 0.05
            self.wing_phase = 0

        elif self.state == "groom":
            self.anim_phase += 0.1
            self.wing_phase += 0.1  # 羽を少し動かす

        elif self.state == "sleep":
            self.anim_phase += 0.02  # ゆっくり呼吸
            self.wing_phase = 0

    # ── 当たり判定 ──
    def hit_test(self, mx, my):
        # 簡易的な円判定
        # Y座標は地面に近いので、少し上に判定を持ってくる
        center_y = self.y - self.body_h
        dist_sq = (mx - self.x) ** 2 + (my - center_y) ** 2
        # 親は大きく、子は小さく
        radius = self.body_w + 10
        return dist_sq < radius**2

    # ── 描画 ──
    def draw(self):
        for item in self.items:
            self.canvas.delete(item)
        self.items.clear()

        self._draw_duck()

    def _draw_duck(self):
        cx = self.x
        cy = self.y
        d = self.direction

        # 状態による変形
        bounce = 0
        head_tilt = 0
        leg_phase = 0
        head_x_offset = 0
        head_y_offset = 0
        body_angle = 0  # 体の傾き（なんとなく）

        if self.state == "walk":
            bounce = math.sin(self.anim_phase * 2) * (2 * self.scale)
            leg_phase = math.sin(self.anim_phase * 2)
            head_tilt = math.sin(self.anim_phase) * 2
            # 歩くときは少し前傾？
        elif self.state == "drag":
            # じたばた
            leg_phase = math.sin(self.anim_phase * 1.5) * 1.5
            head_tilt = math.sin(self.anim_phase * 0.5) * 20
            body_angle = 10
        elif self.state == "groom":
            # グルーミング：頭を背中の方へ
            head_x_offset = -d * 5 * self.scale
            head_y_offset = 3 * self.scale
            head_tilt = 20
        elif self.state == "sleep":
            # 寝る：座る、頭を下げる
            bounce = 5 * self.scale  # 低くなる
            head_x_offset = -d * 3 * self.scale
            head_y_offset = 5 * self.scale
            head_tilt = 10

        # 基準座標
        body_cy = cy - self.body_h + bounce

        # ── 足 ──
        # 奥の足
        if self.state != "sleep":  # 寝るときは足を隠す
            back_leg_x = cx + d * 2 * self.scale + d * leg_phase * 5 * self.scale
            back_leg_y = cy
            self._draw_leg(back_leg_x, back_leg_y)

        # ── 体 ──
        # 卵型に近い形
        body_coords = (
            cx - self.body_w,
            body_cy - self.body_h,
            cx + self.body_w,
            body_cy + self.body_h,
        )
        self.items.append(
            self.canvas.create_oval(body_coords, fill=self.col_body, outline="")
        )

        # お腹の色（下半分を少し明るく）
        self.items.append(
            self.canvas.create_arc(
                body_coords, start=180, extent=180, fill=self.col_belly, outline=""
            )
        )

        # トレードマークの翼の模様（親のみ）
        if self.is_parent:
            # 翼の先端の青/白の模様を表現するのは細かいので省略し、茶色の翼を描く
            pass

        # ── 翼 ──
        wing_w = self.body_w * 0.6
        wing_h = self.body_h * 0.5
        wing_cy = body_cy - 2 * self.scale
        wing_cx = cx - d * 2 * self.scale

        wing_rot = 0
        if self.state == "drag" or (self.state == "falling"):
            wing_rot = math.sin(self.wing_phase) * 30 - 30  # 羽ばたき

        self._draw_wing(wing_cx, wing_cy, wing_w, wing_h, d, wing_rot)

        # ── 尻尾 ──
        tail_x = cx - d * (self.body_w - 5 * self.scale)
        tail_y = body_cy - 2 * self.scale
        # 三角形の尻尾
        tail_pts = [
            (tail_x, tail_y - 3 * self.scale),
            (tail_x, tail_y + 3 * self.scale),
            (tail_x - d * 8 * self.scale, tail_y - 2 * self.scale),  # ピンと上向き
        ]
        self.items.append(
            self.canvas.create_polygon(tail_pts, fill=self.col_body, outline="")
        )

        # ── 頭 ──
        neck_len = (
            10 * self.scale if self.is_parent else 5 * self.scale
        )  # 親は首が少し長い
        head_cx = cx + d * (self.body_w * 0.6) + head_x_offset
        head_cy = body_cy - self.body_h * 0.6 - neck_len + head_y_offset

        # 首
        self.items.append(
            self.canvas.create_line(
                cx + d * (self.body_w * 0.5),
                body_cy - self.body_h * 0.3,
                head_cx,
                head_cy,
                width=self.head_r * 1.5,
                fill=self.col_body,
                capstyle=tk.ROUND,
            )
        )

        # 顔本体
        self.items.append(
            self.canvas.create_oval(
                head_cx - self.head_r,
                head_cy - self.head_r,
                head_cx + self.head_r,
                head_cy + self.head_r,
                fill=self.col_head,
                outline="",
            )
        )

        # 親ガモの特徴：顔の模様（目のライン）
        if self.is_parent:
            self.items.append(
                self.canvas.create_line(
                    head_cx - self.head_r,
                    head_cy - 2,
                    head_cx + self.head_r,
                    head_cy - 2,
                    width=2,
                    fill="#403020",  # 濃い茶色のライン
                )
            )

        # ── くちばし ──
        beak_len = 12 * self.scale
        beak_h = 6 * self.scale
        beak_x = head_cx + d * (self.head_r - 2)
        beak_y = head_cy + 2 * self.scale

        # くちばし本体
        beak_pts = [
            (beak_x, beak_y - beak_h / 2),
            (beak_x, beak_y + beak_h / 2),
            (beak_x + d * beak_len, beak_y + beak_h / 3),
            (beak_x + d * beak_len, beak_y - beak_h / 3),
        ]
        self.items.append(
            self.canvas.create_polygon(beak_pts, fill=self.col_beak, outline="")
        )

        # 親ガモ：くちばしの先の黄色
        if self.is_parent:
            tip_pts = [
                (beak_x + d * (beak_len - 3), beak_y - beak_h / 3),
                (beak_x + d * (beak_len - 3), beak_y + beak_h / 3),
                (beak_x + d * beak_len, beak_y + beak_h / 3),
                (beak_x + d * beak_len, beak_y - beak_h / 3),
            ]
            self.items.append(
                self.canvas.create_polygon(
                    tip_pts, fill=self.PARENT_COLOR_BEAK_TIP, outline=""
                )
            )

        # ── 目 ──
        eye_x = head_cx + d * 3 * self.scale
        eye_y = head_cy - 3 * self.scale
        eye_r = 1.5 * self.scale

        if self.state == "sleep" or self.state == "groom":
            # 閉じた目
            self.items.append(
                self.canvas.create_line(
                    eye_x - 2, eye_y, eye_x + 2, eye_y, fill="black", width=1
                )
            )
        elif self.state == "drag":
            # ＞＜
            self.items.append(
                self.canvas.create_text(
                    eye_x,
                    eye_y,
                    text="＞" if d > 0 else "＜",
                    font=("Arial", int(8 * self.scale)),
                    fill="black",
                )
            )
        else:
            # 普通の目
            self.items.append(
                self.canvas.create_oval(
                    eye_x - eye_r,
                    eye_y - eye_r,
                    eye_x + eye_r,
                    eye_y + eye_r,
                    fill="black",
                    outline="",
                )
            )
            # ハイライト
            self.items.append(
                self.canvas.create_oval(
                    eye_x,
                    eye_y - eye_r * 0.5,
                    eye_x + eye_r * 0.5,
                    eye_y,
                    fill="white",
                    outline="",
                )
            )

        # ── 手前の足 ──
        if self.state != "sleep":
            front_leg_x = cx + d * 2 * self.scale - d * leg_phase * 5 * self.scale
            front_leg_y = cy
            # 上下に動く
            if self.state == "walk":
                lift = (
                    max(
                        0,
                        -math.sin(
                            self.anim_phase * 2 + (math.pi if leg_phase < 0 else 0)
                        ),
                    )
                    * 5
                    * self.scale
                )
                front_leg_y -= lift

            self._draw_leg(front_leg_x, front_leg_y)

    def _draw_leg(self, x, y):
        # 水かきのある足
        scale = self.scale
        foot_w = 8 * scale
        foot_h = 3 * scale
        self.items.append(
            self.canvas.create_polygon(
                x,
                y,
                x - foot_w,
                y + foot_h,
                x + foot_w,
                y + foot_h,
                fill=self.col_leg,
                outline="",
            )
        )

    def _draw_wing(self, cx, cy, w, h, d, rot_deg):
        # 翼（楕円を変形）
        # 回転は簡易的に座標計算で
        # 本来は polygon で形を作る

        # 翼の形（涙型）
        pts = [
            (cx - w, cy),
            (cx, cy - h),
            (cx + w, cy),
            (cx, cy + h * 0.5),
        ]

        # d (向き) と rot_deg (回転) を反映
        final_pts = []
        rad = math.radians(rot_deg)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        for px, py in pts:
            # 原点中心に
            ox, oy = px - cx, py - cy
            # 向き反転
            ox *= d
            # 回転
            rx = ox * cos_a - oy * sin_a
            ry = ox * sin_a + oy * cos_a
            # 戻す
            final_pts.append(cx + rx)
            final_pts.append(cy + ry)

        self.items.append(
            self.canvas.create_polygon(
                final_pts, fill=self.col_wing, outline="", smooth=True
            )
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  アプリ本体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class App:
    TICK_MS = 30

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Karugamo Family")
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        tb_left, tb_top, tb_right, tb_bottom = get_taskbar_rect()

        # ウィンドウサイズ設定
        self.win_h = 160
        self.win_y = tb_top - self.win_h
        self.win_w = self.screen_w
        self.ground_y = self.win_h - 2

        self.root.geometry(f"{self.win_w}x{self.win_h}+0+{self.win_y}")

        # 透明背景
        self.trans_color = "#010101"
        self.root.attributes("-transparentcolor", self.trans_color)
        self.root.config(bg=self.trans_color)

        self.canvas = tk.Canvas(
            self.root,
            width=self.win_w,
            height=self.win_h,
            bg=self.trans_color,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()

        # クリックスルー
        self.root.update_idletasks()
        self.hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)
        user32.SetWindowPos(
            self.hwnd,
            HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )

        # ── カルガモ生成 ──
        self.karugamos = []

        # 初期配置：親1羽、子3羽
        start_x = self.screen_w // 2
        # 親
        self.karugamos.append(
            Karugamo(self.canvas, self.ground_y, x=start_x, is_parent=True)
        )
        # 子 (親の後ろに並ばせるように配置)
        for i in range(1, 4):
            # 少しずつずらして配置
            child_x = start_x - (i * 40)
            self.karugamos.append(
                Karugamo(self.canvas, self.ground_y, x=child_x, is_parent=False)
            )

        # ── ドラッグ管理 ──
        self.dragging = None
        self.drag_offset_x = 0
        self.drag_offset_y = 0

        # イベント
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", self.on_right_click)

        # コンテキストメニュー
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(
            label="親ガモを呼ぶ", command=lambda: self.menu_add(True)
        )
        self.context_menu.add_command(
            label="子ガモを呼ぶ", command=lambda: self.menu_add(False)
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(label="お家に帰す", command=self.menu_remove)
        self.context_menu.add_command(label="大家族にする", command=self.menu_add_many)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="終了", command=self.menu_exit)

        # トレイアイコン
        self._setup_tray()

        self.tick()
        self.root.mainloop()

    def on_click(self, event):
        mx, my = event.x, event.y
        # 手前のものから判定（リストの逆順）
        for k in reversed(self.karugamos):
            if k.hit_test(mx, my):
                k.start_drag()
                self.dragging = k
                self.drag_offset_x = k.x - mx
                self.drag_offset_y = k.y - my
                return

    def on_drag(self, event):
        if self.dragging:
            self.dragging.x = event.x + self.drag_offset_x
            self.dragging.y = event.y + self.drag_offset_y
            self.dragging.x = max(20, min(self.screen_w - 20, self.dragging.x))
            self.dragging.y = max(0, min(self.screen_h, self.dragging.y))

    def on_release(self, event):
        if self.dragging:
            self.dragging.end_drag()
            self.dragging = None

    def _add_karugamo(self, is_parent):
        x = random.randint(50, self.screen_w - 50)
        k = Karugamo(self.canvas, self.ground_y, x=x, is_parent=is_parent)
        self.karugamos.append(k)

    def menu_add(self, is_parent):
        self._add_karugamo(is_parent)

    def menu_remove(self):
        # 右クリックされたもの、または最後に追加されたもの
        if hasattr(self, "target_k") and self.target_k in self.karugamos:
            target = self.target_k
        elif self.karugamos:
            target = self.karugamos[-1]
        else:
            return

        for item in target.items:
            self.canvas.delete(item)
        target.items.clear()

        if target in self.karugamos:
            self.karugamos.remove(target)

    def menu_add_many(self):
        # 親1、子4くらい増やす
        self._add_karugamo(True)
        for _ in range(4):
            self._add_karugamo(False)

    def on_right_click(self, event):
        clicked_k = None
        for k in reversed(self.karugamos):
            if k.hit_test(event.x, event.y):
                clicked_k = k
                break

        if clicked_k:
            self.target_k = clicked_k
            self.context_menu.post(event.x_root, event.y_root)

    def menu_exit(self):
        self._quit()

    def _quit(self):
        try:
            self.tray_icon.stop()
        except:
            pass
        self.root.destroy()

    def _setup_tray(self):
        try:
            import pystray
            from PIL import Image, ImageDraw

            # 簡易アイコン
            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            # 親ガモっぽい色
            draw.ellipse([10, 15, 54, 49], fill="#A08060")  # 体
            draw.ellipse([40, 10, 60, 30], fill="#A08060")  # 頭
            draw.polygon([(58, 20), (64, 25), (58, 30)], fill="#202020")  # くちばし

            def on_quit(icon, item):
                icon.stop()
                self.root.after(0, self.root.destroy)

            menu = pystray.Menu(
                pystray.MenuItem("終了", on_quit),
            )

            self.tray_icon = pystray.Icon("karugamo", img, "カルガモ親子", menu)
            t = threading.Thread(target=self.tray_icon.run, daemon=True)
            t.start()
        except ImportError:
            pass

    def tick(self):
        for k in self.karugamos:
            k.update(self.screen_w)
            k.draw()

        if random.random() < 0.05:
            try:
                user32.SetWindowPos(
                    self.hwnd,
                    HWND_TOPMOST,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )
            except:
                pass

        self.root.after(self.TICK_MS, self.tick)


if __name__ == "__main__":
    App()
