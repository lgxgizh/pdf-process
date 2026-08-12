# -*- coding: utf-8 -*-
"""将中文 Markdown 转换为 PDF（Typst 渲染方案）。

方案：自定义 md -> Typst 转换器（无需 pandoc），再调用 typst 编译出 PDF。
依赖：typst 可执行文件（默认 D:\\typst\\typst.exe，可用环境变量 TYPST_BIN 指定）。
用法：python md_to_pdf_typst.py <md文件1> [md文件2 ...]
"""

import base64
import html as html_lib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

import config

TYPST_CANDIDATES = [
    r"D:\typst\typst.exe",
]

MATH_INLINE_RE = re.compile(r"\$\$[^$\n]*\$\$|\$[^$\n]*\$")
CODE_SPAN_RE = re.compile(r"`[^`\n]*`")
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")

PREAMBLE = """\
#set page(paper: "a4", margin: (x: 1.8cm, y: 1.6cm))
#set text(font: ("New Computer Modern", "Microsoft YaHei", "SimSun"), size: 11pt)
#set par(justify: true)
#show heading: set text(size: 1.35em)
#set table(stroke: 0.6pt, inset: 4pt, align: center)
"""


# ============ 数学公式：LaTeX -> 结构化 AST -> Typst ============
# 不把 LaTeX 当可直接透传的格式：先解析成结构树，再由发射器统一
# 控制间距与括号，从根上避免符号粘连 / 变量名合并 / modifier 解析问题。

_SYMBOL_MAP = {
    "pm": "plus.minus", "circ": "degree", "times": "times", "cdot": "dot.circle",
    "le": "le", "ge": "ge", "neq": "neq", "infty": "infinity",
    "alpha": "alpha", "beta": "beta", "gamma": "gamma", "delta": "delta",
    "mu": "mu", "sigma": "sigma", "theta": "theta", "lambda": "lambda",
    "pi": "pi", "Delta": "Delta", "Omega": "Omega", "%": "percent",
}


class _Seq:
    def __init__(self, items):
        self.items = items


class _Text:
    def __init__(self, s):
        self.s = s


class _Num:
    def __init__(self, s):
        self.s = s


class _Char:
    def __init__(self, c):
        self.c = c


class _Sym:
    def __init__(self, name):
        self.name = name


class _Group:
    def __init__(self, seq):
        self.seq = seq


class _Sup:
    def __init__(self, base, expr):
        self.base, self.expr = base, expr


class _Sub:
    def __init__(self, base, expr):
        self.base, self.expr = base, expr


class _Upright:
    def __init__(self, text):
        self.text = text


class _Frac:
    def __init__(self, num, den):
        self.num, self.den = num, den


class _Sqrt:
    def __init__(self, x):
        self.x = x


class _ScriptOnly:
    """无基座的上下标（如脚注星号 *^{}）：退化为文字。"""

    def __init__(self, expr):
        self.expr = expr


_TOKEN_RE = re.compile(
    r"\\[a-zA-Z]+"           # 命令 \pm
    r"|\\[^\s]"              # 转义字符 \% 等
    r"|\d+(?:[.,]\d+)?"      # 数字（含小数逗号）
    r"|[a-zA-Z]+"            # 单词（变量/化学式）
    r"|[{}^_]"               # 结构符号
    r"|\S"                   # 运算符/标点
    r"|\s+",
    re.X,
)


def _tokenize(s):
    toks = []
    for t in _TOKEN_RE.findall(s):
        if not t.strip():
            continue
        if t == "{":
            toks.append(("LB", t))
        elif t == "}":
            toks.append(("RB", t))
        elif t == "^":
            toks.append(("SUP", t))
        elif t == "_":
            toks.append(("SUB", t))
        elif t.startswith("\\"):
            name = t[1:]
            toks.append(("CMD", name) if name.isalpha() else ("CHAR", name))
        elif t[0].isdigit():
            toks.append(("NUM", t))
        elif t[0].isalpha():
            toks.append(("WORD", t))
        else:
            toks.append(("CHAR", t))
    # \left / \right 只是定界符修饰，typst 自动适配尺寸，直接丢弃
    return [t for t in toks if not (t[0] == "CMD" and t[1] in ("left", "right"))]


def _parse_math(s):
    toks = _tokenize(s)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        t = toks[pos[0]]
        pos[0] += 1
        return t

    def parse_seq(stop_rb=False):
        items = []
        while True:
            t = peek()
            if t is None or (stop_rb and t[0] == "RB"):
                break
            if t[0] in ("SUP", "SUB"):
                take()
                expr = parse_script_expr()
                if items:
                    base = items.pop()
                    items.append(_Sup(base, expr) if t[0] == "SUP" else _Sub(base, expr))
                else:
                    items.append(_ScriptOnly(expr))
            else:
                items.append(parse_atom())
        return _Seq(items)

    def parse_script_expr():
        t = peek()
        if t and t[0] == "LB":
            take()
            inner = parse_seq(stop_rb=True)
            if peek() and peek()[0] == "RB":
                take()
            return inner
        return parse_atom()

    def parse_group():
        inner = parse_seq(stop_rb=True)
        if peek() and peek()[0] == "RB":
            take()
        return inner

    def parse_cmd(name):
        if name in ("mathrm", "text"):
            if peek() and peek()[0] == "LB":
                take()
                inner = parse_seq(stop_rb=True)
                if peek() and peek()[0] == "RB":
                    take()
                return _Upright(_plain(inner))
            return _Upright(name)
        if name == "frac":
            num = parse_group() if peek() and peek()[0] == "LB" else parse_atom()
            den = parse_group() if peek() and peek()[0] == "LB" else parse_atom()
            return _Frac(num, den)
        if name == "sqrt":
            x = parse_group() if peek() and peek()[0] == "LB" else parse_atom()
            return _Sqrt(x)
        if name in _SYMBOL_MAP:
            return _Sym(_SYMBOL_MAP[name])
        return _Upright(name)  # 未知命令降级为文字，保证能编译

    def parse_atom():
        t = take()
        kind, val = t
        if kind == "LB":
            return _Group(parse_group())
        if kind == "NUM":
            return _Num(val)
        if kind == "WORD":
            return _Text(val)
        if kind == "CHAR":
            if val == "%":
                return _Sym("percent")
            return _Char(val)
        if kind == "CMD":
            return parse_cmd(val)
        return _Text(val)

    return parse_seq()


def _plain(node):
    r"""节点的纯文本内容（用于 \mathrm 与孤立上下标）。"""
    if isinstance(node, _Seq):
        return "".join(_plain(i) for i in node.items)
    if isinstance(node, (_Text, _Num, _Char)):
        return node.s if isinstance(node, _Text) else (node.s if isinstance(node, _Num) else node.c)
    if isinstance(node, _Sym):
        return node.name
    if isinstance(node, _Upright):
        return node.text
    if isinstance(node, _Group):
        return _plain(node.seq)
    if isinstance(node, (_Sup, _Sub, _Frac, _Sqrt)):
        return _plain(node.base) if isinstance(node, (_Sup, _Sub)) else ""
    return ""


def _is_simple(node):
    """单个 token 即可裸写的上下标内容（不加括号）。"""
    return (isinstance(node, (_Num, _Char)) or
            (isinstance(node, _Text) and len(node.s) == 1) or
            isinstance(node, _Sym))


def _emit(node):
    if isinstance(node, _Seq):
        return " ".join(_emit(i) for i in node.items if _emit(i))
    if isinstance(node, _Group):
        return "(" + _emit(node.seq) + ")"
    if isinstance(node, _Text):
        return node.s if len(node.s) == 1 else 'upright("%s")' % node.s
    if isinstance(node, _Num):
        return node.s
    if isinstance(node, _Char):
        return "ast" if node.c == "*" else node.c
    if isinstance(node, _Sym):
        return node.name
    if isinstance(node, _Upright):
        return 'upright("%s")' % node.text.replace('"', "'")
    if isinstance(node, _Frac):
        return "(" + _emit(node.num) + ")/(" + _emit(node.den) + ")"
    if isinstance(node, _Sqrt):
        return "sqrt(" + _emit(node.x) + ")"
    if isinstance(node, _ScriptOnly):
        return 'upright("%s")' % _plain(node.expr)
    if isinstance(node, (_Sup, _Sub)):
        caret = "^" if isinstance(node, _Sup) else "_"
        base = _emit(node.base)
        if _is_simple(node.expr):
            return base + caret + _emit(node.expr)
        return base + caret + "(" + _emit(node.expr) + ")"
    return ""


def _math_to_typst(s):
    """LaTeX 公式字符串 -> Typst 数学源码（结构化解析后发射）。"""
    return _emit(_parse_math(s))


def _protect_inline(text, placeholders):
    """把行内公式/代码提取为占位符，避免转义误伤；公式内容做 LaTeX->Typst 适配。"""

    def protect(m):
        span = m.group(0)
        if span.startswith("$"):
            display = span.startswith("$ ") and span.endswith(" $")
            inner = _math_to_typst(span[1:-1])
            span = ("$ " if display else "$") + inner + (" $" if display else "$")
        placeholders.append(span)
        return "\x00%d\x00" % (len(placeholders) - 1)

    text = MATH_INLINE_RE.sub(protect, text)
    text = CODE_SPAN_RE.sub(protect, text)
    return text


def _restore_inline(text, placeholders):
    for i, p in enumerate(placeholders):
        text = text.replace("\x00%d\x00" % i, p)
    return text


_IMG_CACHE = {}  # 图片解析缓存：url -> 可加载路径（相对工作目录的文件名）或 None（失败跳过）
_IMG_SEQ = [0]   # 下载图片的序号


def _sniff_ext(data):
    """按文件头魔数判断真实图片格式（URL 扩展名不可信，如 .jpg 实为 PNG）。"""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"<svg":
        return ".svg"
    return ".png"


def _save_img(data, img_dir):
    """保存图片数据；img_dir 存在则写入其中并返回相对文件名
    （typst 对 Windows 绝对路径支持不佳，统一用与 .typ 同目录的相对路径），
    否则写入系统临时目录返回绝对路径。"""
    ext = _sniff_ext(data)
    if img_dir is not None:
        name = "img_%d%s" % (_IMG_SEQ[0], ext)
        (img_dir / name).write_bytes(data)
        _IMG_SEQ[0] += 1
        return name
    fd, tmp = tempfile.mkstemp(prefix="pdf_en2cn_img_", suffix=ext)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return Path(tmp).as_posix()


def _resolve_img(url, base_dir, img_dir=None):
    """把图片引用解析为 typst 可加载的路径；失败返回 None（跳过该图）。

    - http(s): 预下载（死链/过期签名 URL 优雅跳过，避免整篇编译失败）
    - data: base64 内嵌图片：解码落盘
    - 本地相对/绝对路径：文件存在才返回
    """
    if url in _IMG_CACHE:
        return _IMG_CACHE[url]
    path = None
    try:
        if url.startswith("data:"):
            m = re.match(r"^data:image/([a-zA-Z0-9.+-]+);base64,(.*)$", url, re.S)
            if m:
                path = _save_img(base64.b64decode(m.group(2)), img_dir)
        elif url.startswith(("http://", "https://")):
            resp = requests.get(url, timeout=30)
            if resp.status_code == 200 and resp.content:
                path = _save_img(resp.content, img_dir)
        else:
            p = os.path.join(base_dir, url) if base_dir else url
            if os.path.exists(p):
                if img_dir:
                    with open(p, "rb") as f:
                        path = _save_img(f.read(), img_dir)
                else:
                    path = Path(p).as_posix()
    except Exception:
        path = None
    _IMG_CACHE[url] = path
    return path


def _clear_img_cache():
    for p in _IMG_CACHE.values():
        if p and not os.path.isabs(p):
            continue  # 相对路径文件位于工作目录，随 rmtree 清理
        if p:
            try:
                os.remove(p)
            except OSError:
                pass
    _IMG_CACHE.clear()
    _IMG_SEQ[0] = 0


def _inline(text, base_dir=None, img_dir=None):
    """行内元素转换：加粗/斜体/链接/图片/HTML 标签/特殊字符转义。"""
    placeholders = []
    text = _protect_inline(text, placeholders)

    def shield(snippet):
        """生成 typst 指令后立即放入占位符，防止后续 # 转义破坏指令。"""
        placeholders.append(snippet)
        return "\x00%d\x00" % (len(placeholders) - 1)

    # 图片（含 HTML <img>）：先解析为可加载路径，再屏蔽
    def img_sub(url):
        p = _resolve_img(url, base_dir, img_dir)
        return shield('#image("%s")' % p) if p else ""

    text = re.sub(r"<img[^>]*src=['\"]([^'\"]+)['\"][^>]*>",
                  lambda m: img_sub(m.group(1)), text)
    text = IMG_RE.sub(lambda m: img_sub(m.group(2)), text)
    # 链接：同样屏蔽
    text = LINK_RE.sub(lambda m: shield('#link("%s")[%s]' % (m.group(2), m.group(1))), text)

    # 强调：md **bold** -> *bold*；md *italic* / _italic_ -> _italic_
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"_*\1*_", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"_\1_", text)
    text = re.sub(r"(?<!_)_([^_\n]+?)_(?!_)", r"_\1_", text)
    text = re.sub(r"~~(.+?)~~", lambda m: shield("#strike[%s]" % m.group(1)), text)

    # HTML 行内标签
    text = re.sub(r"<sub>(.*?)</sub>", lambda m: shield("#sub[%s]" % m.group(1)), text, flags=re.S)
    text = re.sub(r"<sup>(.*?)</sup>", lambda m: shield("#sup[%s]" % m.group(1)), text, flags=re.S)
    text = re.sub(r"<b>(.*?)</b>", r"*\1*", text, flags=re.S)
    text = re.sub(r"<i>(.*?)</i>", r"_\1_", text, flags=re.S)
    text = re.sub(r"<u>(.*?)</u>", lambda m: shield("#underline[%s]" % m.group(1)), text, flags=re.S)
    text = re.sub(r"<br\s*/?>", " \\ ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)

    # 剩余特殊字符转义（公式/代码已保护）
    text = text.replace("\\", "\\\\").replace("#", "\\#")
    text = re.sub(r"\$", r"\\$", text)  # 孤立 $（无配对的）
    text = text.replace("@", r"\@").replace("~", r"\~")  # @ 是引用语法，~ 是不换行空格

    return _restore_inline(text, placeholders)


_TABLE_RE = re.compile(r"<table[^>]*>.*?</table>", re.S)
_ROW_RE = re.compile(r"<t[r|h][^>]*>(.*?)</t[r|h]>", re.S)
_CELL_RE = re.compile(r"<t[d|h][^>]*>(.*?)</t[d|h]>", re.S)


def _html_table_to_typst(block, base_dir=None, img_dir=None):
    rows = []
    for rm in _ROW_RE.finditer(block):
        cells = [_inline(cm.group(1).strip(), base_dir, img_dir).strip() for cm in _CELL_RE.finditer(rm.group(1))]
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    cols = ", ".join(["auto"] * width)
    cells = []
    for r, row in enumerate(rows):
        for c in range(width):
            cell = row[c] if c < len(row) else ""
            if r == 0:  # 首行加粗作为表头
                cell = "*%s*" % cell if cell else cell
            cells.append("[%s]" % cell)
    return "#table(columns: (%s), %s)" % (cols, ", ".join(cells))


def _convert(text, base_dir=None, img_dir=None):
    blocks = []
    lines = text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        # 围栏代码块：与 typst 语法一致，原样保留
        if line.lstrip().startswith("```"):
            fence = line
            buf = [line]
            i += 1
            while i < n and not lines[i].lstrip().startswith("```"):
                buf.append(lines[i])
                i += 1
            if i < n:
                buf.append(lines[i])
                i += 1
            blocks.append("\n".join(buf))
            continue

        # HTML 表格
        if "<table" in line:
            buf = [line]
            while i + 1 < n and "</table>" not in line:
                i += 1
                line = lines[i]
                buf.append(line)
            blocks.append(_html_table_to_typst("\n".join(buf), base_dir, img_dir))
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            blocks.append("=" * level + " " + _inline(m.group(2), base_dir, img_dir))
            i += 1
            continue

        # 引用
        if line.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(_inline(lines[i][1:].strip(), base_dir, img_dir))
                i += 1
            blocks.append("#quote[\n%s\n]" % " \\\n".join(buf))
            continue

        # 分割线
        if re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", line):
            blocks.append("#line(length: 100%)")
            i += 1
            continue

        # 列表行（含缩进嵌套）
        m = re.match(r"^(\s*)([-+*])\s+(.*)$", line)
        if m:
            marker = "-" if m.group(2) in "-*" else "+"
            blocks.append("%s%s %s" % (m.group(1), marker, _inline(m.group(3), base_dir, img_dir)))
            i += 1
            continue
        m = re.match(r"^(\s*)\d+[.)]\s+(.*)$", line)
        if m:
            blocks.append("%s+ %s" % (m.group(1), _inline(m.group(2), base_dir, img_dir)))
            i += 1
            continue

        # 空行
        if not line.strip():
            i += 1
            continue

        # 段落：收集连续文本行
        buf = []
        while i < n and lines[i].strip() and not lines[i].startswith(("#", ">", "```")) \
                and "<table" not in lines[i] and not re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", lines[i]) \
                and not re.match(r"^\s*([-+*]|\d+[.)])\s+", lines[i]):
            buf.append(lines[i])
            i += 1
        blocks.append(_inline("\n".join(buf).strip(), base_dir, img_dir))

    return "\n\n".join(b for b in blocks if b.strip())


def md_to_typst(text, base_dir=None, img_dir=None):
    """Markdown -> Typst 源码（含页面/字体设置）。"""
    return PREAMBLE + "\n" + _convert(text, base_dir, img_dir)


def find_typst():
    env = os.environ.get("TYPST_BIN")
    if env and os.path.exists(env):
        return env
    for p in TYPST_CANDIDATES:
        if os.path.exists(p):
            return p
    return shutil.which("typst")


def md_to_pdf(md_path, out_pdf) -> None:
    md_path = Path(md_path)
    out_pdf = Path(out_pdf)
    typst = find_typst()
    if not typst:
        raise RuntimeError("未找到 typst，请安装或设置环境变量 TYPST_BIN（如 D:\\typst\\typst.exe）")

    workdir = Path(tempfile.mkdtemp(prefix="pdf_en2cn_typst_"))
    try:
        # 先建工作目录：下载的图片写入其中，源文件用相对路径引用（typst 不支持 Windows 绝对路径）
        source = md_to_typst(md_path.read_text(encoding="utf-8"),
                             base_dir=md_path.parent, img_dir=workdir)
        tmp_typ = workdir / (md_path.stem + ".typ")
        tmp_typ.write_text(source, encoding="utf-8")
        cmd = [typst, "compile", str(tmp_typ), str(out_pdf.resolve())]
        subprocess.run(cmd, check=True, timeout=300,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not out_pdf.exists() or out_pdf.stat().st_size == 0:
            raise RuntimeError("typst 未生成有效 PDF")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        _clear_img_cache()


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("用法：python md_to_pdf_typst.py <md文件1> [md文件2 ...]")
    if not find_typst():
        raise SystemExit("未找到 typst，请安装或设置环境变量 TYPST_BIN")

    for arg in sys.argv[1:]:
        md_path = Path(arg)
        if not md_path.exists():
            print("跳过（不存在）：%s" % md_path)
            continue
        out_pdf = md_path.with_suffix(".pdf")
        try:
            md_to_pdf(md_path, out_pdf)
            print("OK: %s -> %s (%d bytes)" % (md_path.name, out_pdf.name, out_pdf.stat().st_size))
        except Exception as e:
            print("FAIL: %s - %s" % (md_path.name, e))


if __name__ == "__main__":
    main()
