"""A reserved or external caption band and a narration-only listening card."""

from functools import lru_cache
from importlib import import_module
from pathlib import Path

from timeline import stamp


class Graphics:
    """Load image tools only for rendering. All fonts and brand choices belong to the project."""

    def __init__(self, root: Path, project: dict):
        self.image = import_module("PIL.Image")
        self.draw = import_module("PIL.ImageDraw").Draw
        self.truetype = import_module("PIL.ImageFont").truetype
        self.font = str(root / project["font"])
        self.project = project
        self.face = lru_cache(maxsize=48)(self._load_face)
        self.palette = {
            "paper": "#ffffff",
            "ink": "#17222b",
            "accent": "#255688",
            "muted": "#455868",
            "line": "#ced8de",
            "empty": "#e0e6eb",
            "active": "#255688",
            **project.get("colors", {}),
        }

    def _load_face(self, size: int, weight: int):
        face = self.truetype(self.font, size * 2)
        try:
            axes = face.get_variation_axes()
        except OSError:  # A single static font.
            return face
        face.set_variation_by_axes(
            [
                max(a["minimum"] or 0, min(weight, a["maximum"] or weight))
                if a["name"] == b"Weight"
                else a["default"] or 0
                for a in axes
            ]
        )
        return face

    def label(self, pen, x, baseline, text, size, weight, color, space, minimum=15) -> None:
        while size > minimum and self.face(size, weight).getlength(text) > space * 2:
            size -= 1
        font = self.face(size, weight)
        if "\n" in text or font.getlength(text) > space * 2:
            raise ValueError(f"文字が収まりません。短くしてください {text}")
        pen.text((2 * x, 2 * baseline), text, font=font, fill=self.palette[color], anchor="ls")

    def band(self, width: int, height: int, index: int, phase: float) -> bytes:
        colors = self.palette
        image = self.image.new("RGB", (2560, 192), colors["paper"])
        pen = self.draw(image)
        pen.rectangle((0, 188, 2559, 191), fill=colors["line"])
        if index >= 0:
            scenes = self.project["segments"]
            last = index == len(scenes) - 1
            final_label = self.project.get("endLabel", "") if last else ""
            credit = self.project.get("credit", "") if last else ""
            offset = int(bool(self.project.get("introLabel")))
            steps = len(scenes) - bool(self.project.get("endLabel")) - offset
            if offset and steps < 1:
                raise ValueError("導入と完了のほかに操作が必要です")
            if offset and index == 0:
                self.label(pen, 54, 62, self.project["introLabel"], 28, 650, "accent", 60)
                self.label(pen, 121, 62, scenes[0]["caption"], 36, 600, "ink", 850)
                self.label(pen, 1042, 60, f"全 {steps} ステップ", 24, 550, "muted", 190)
                return image.resize((width, height), self.image.Resampling.LANCZOS).tobytes()
            index -= offset
            q = phase**2 * (3 - 2 * phase)
            self.label(pen, 54, 62, final_label or f"{index + 1:02}", 28 if final_label else 35, 650, "accent", 60)
            self.label(
                pen,
                121,
                62 + int(4 * (1 - q)),
                scenes[index + offset]["caption"],
                36,
                600,
                "ink",
                610 if credit else 886,
                minimum=25,
            )
            if credit:
                self.label(pen, 758, 59, credit, 19, 480, "muted", 265)
            # Long tutorials get a continuous bar instead of many tiny dots.
            for pos in range(steps if steps <= 8 else 1):
                step = 192 / steps if steps <= 8 else 192
                x = round((1234 - step * (steps - pos)) * 2) if steps <= 8 else 2084
                length = round((step - 8) * 2)
                pen.rounded_rectangle((x, 91, x + length, 101), 5, fill=colors["empty"])
                fraction = max(0, min(1, index + q - pos)) if steps <= 8 else min(1, (index + q) / steps)
                if fraction:
                    pen.rounded_rectangle((x, 91, x + round(fraction * length), 101), 5, fill=colors["active"])
        return image.resize((width, height), self.image.Resampling.LANCZOS).tobytes()

    def bands(self, width: int, height: int, fps: int, frames: int):
        scenes = self.project["segments"]
        step = 0
        last = None
        for frame in range(frames):
            t = frame / fps
            while step < len(scenes) and t >= scenes[step]["end"]:
                step += 1
            visible = step < len(scenes) and t >= scenes[step]["start"]
            phase = min(1, (t - scenes[step]["start"]) / 0.22) if visible else 0
            key = (step if visible else -1, phase)
            if key != last:
                pixels = self.band(width, height, *key)
                last = key
            yield pixels

    def paragraph(self, pen, text: str, base: int, size: int, weight: int, color: str, lines: int) -> None:
        for pt in range(size, 23, -1):
            font = self.face(pt, weight)
            rows = [""]
            for char in text:
                if font.getlength(rows[-1] + char) > 2208:
                    rows.append("")
                rows[-1] += char
            if len(rows) <= lines:
                for n, row in enumerate(rows):
                    self.label(pen, 84, base + n * (pt + 14), row, pt, weight, color, 1104)
                return
        raise ValueError("読みの確認用に長い発話を分割してください")

    def card(self, check: dict, index: int, total: int, start: float) -> bytes:
        image = self.image.new("RGB", (2560, 1440), self.palette["paper"])
        pen = self.draw(image)
        self.label(pen, 84, 93, "読み方の確認", 29, 640, "accent", 400)
        self.label(pen, 1070, 93, f"{index:02}  /  {total:02}", 25, 540, "muted", 150)
        pen.rectangle((168, 245, 2392, 248), fill=self.palette["line"])
        self.label(pen, 84, 196, "確認する言葉と読み", 22, 500, "muted", 560)
        terms = "　 / 　".join(f"{word}（{value or '要確認'}）" for word, value in check["terms"].items())
        self.paragraph(pen, terms or "文全体の読みとアクセント", 276, 46, 650, "accent", 2)
        self.label(pen, 84, 409, "本編のナレーション", 22, 500, "muted", 560)
        self.paragraph(pen, check["voice"], 480, 36, 550, "ink", 3)
        pen.rectangle((168, 1246, 2392, 1248), fill=self.palette["line"])
        self.label(
            pen,
            84,
            673,
            f"場面 {check['scenes'][0]:02}　　{stamp(start)[3:8] if start < 3600 else stamp(start)[:8]}",
            22,
            500,
            "muted",
            430,
        )
        self.label(pen, 844, 673, self.project.get("credit", ""), 20, 480, "muted", 355)
        return image.resize((1280, 720), self.image.Resampling.LANCZOS).tobytes()
