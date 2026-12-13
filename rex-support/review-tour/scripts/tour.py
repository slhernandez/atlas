#!/usr/bin/env python3
"""review-tour: walk a diff in Vim beside Claude, in Rex.

  tour.py make [RANGE]                 write the tour (one stop per changed hunk); print the stops
  tour.py open [--session NAME] [--no-focus]
                                       open the tour in a split right of this pane, or in a new
                                       tab of session NAME when this agent is not in a Rex pane
  tour.py where                        where the cursor is, with the code around it
  tour.py go N|next|prev               move the tour to stop N, the next stop or the previous one
  tour.py close                        close the tour pane and delete the tour files

Run it inside the repository. RANGE is anything `git diff` takes. The default, HEAD,
is the staged and unstaged changes plus untracked files. The tour shows the files on
disk, so a range must end at what is checked out (for a branch: BASE...HEAD).
The tour files live in <git dir>/review-tour/.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse

VIM_SCRIPT = "\n".join([
    "\" review-tour: records the cursor for Claude and adds tour keys.",
    "let s:pos = expand('<sfile>:p:h') . '/pos'",
    "function! s:TourPos() abort",
    "  let l:stop = getqflist({'idx': 0}).idx",
    "  if &buftype ==# 'quickfix'",
    "    let l:where = 'list ' . line('.')",
    "  else",
    "    let l:where = fnamemodify(expand('%'), ':.') . ':' . line('.') . ':' . col('.')",
    "  endif",
    "  call writefile([l:where, 'stop ' . l:stop], s:pos)",
    "endfunction",
    "augroup ReviewTour",
    "  autocmd!",
    "  autocmd CursorMoved,BufEnter,WinEnter * call s:TourPos()",
    "augroup END",
    "nnoremap <silent> ]q :cnext<CR>zz",
    "nnoremap <silent> [q :cprevious<CR>zz",
    "set cursorline",
    "botright copen 8",
    "wincmd p",
    "normal! zz",
    "call s:TourPos()",
    "",
])

HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
STOP = re.compile(r"^(.+?):(\d+):(\d+):\s?(.*)$")


def die(message, code=1):
    sys.stderr.write("review-tour: %s\n" % message)
    sys.exit(code)


def read(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def git(*args, cwd=None):
    proc = subprocess.run(["git"] + list(args), capture_output=True, text=True, cwd=cwd)
    if proc.returncode != 0:
        die("git %s: %s" % (" ".join(args), proc.stderr.strip()))
    return proc.stdout


def where_repo():
    top = git("rev-parse", "--show-toplevel").strip()
    tour = os.path.join(git("rev-parse", "--absolute-git-dir").strip(), "review-tour")
    return top, tour


def find_rex():
    if os.environ.get("REX_BIN"):
        return os.environ["REX_BIN"]
    bin_dir = os.environ.get("REX_BIN_DIR")
    if bin_dir and os.access(os.path.join(bin_dir, "rex"), os.X_OK):
        return os.path.join(bin_dir, "rex")
    pattern = os.path.expanduser(
        "~/Library/Application Support/com.superlogical.rex/RexServer/"
        "Versions/*/Rex Server.app/Contents/MacOS/rex")

    def build(path):
        match = re.search(r"/Versions/(\d+)/", path)
        return int(match.group(1)) if match else -1

    found = [p for p in glob.glob(pattern) if os.access(p, os.X_OK)]
    if found:
        return max(found, key=build)
    if shutil.which("rex"):
        return shutil.which("rex")
    die("cannot find the rex CLI; set REX_BIN to its path")


def server_address():
    if os.environ.get("REX_SERVER"):
        return os.environ["REX_SERVER"]
    sock = os.path.expanduser("~/Library/Application Support/rex/server.sock")
    return "unix://" + urllib.parse.quote(sock)


def rex(*args, tolerate=False):
    proc = subprocess.run([find_rex(), "--autostart=false", "-S", server_address()] + list(args),
                          capture_output=True, text=True)
    if proc.returncode == 0:
        return proc.stdout
    if tolerate:
        return None
    die("rex %s: %s" % (" ".join(args), (proc.stderr or proc.stdout).strip()))


def tour_session(tour):
    """The Rex session that holds the tour pane: a session name, or a block ID in it.

    Rex looks a pane up inside a session, and only in the caller's own session
    without -s, so every pane command names this session."""
    path = os.path.join(tour, "session")
    return read(path).strip() if os.path.exists(path) else ""


def alive_block(tour):
    """The tour pane's block ID while the pane exists; forgets a closed pane."""
    path = os.path.join(tour, "block")
    if not os.path.exists(path):
        return None
    block = read(path).strip()
    if rex("block", "inspect", "-s", tour_session(tour), block, "--json", tolerate=True) is None:
        os.remove(path)
        return None
    return block


C_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}


def unquote(path):
    """A path as git prints it. Git C-quotes a name with special characters: "tab\\there.txt"."""
    path = path.rstrip("\t")
    if len(path) < 2 or path[0] != '"' or path[-1] != '"':
        return path
    body, out, i = path[1:-1], bytearray(), 0
    while i < len(body):
        octal = body[i + 1:i + 4]
        if body[i] == "\\" and body[i + 1:i + 2] in C_ESCAPES:
            out.append(C_ESCAPES[body[i + 1]])
            i += 2
        elif body[i] == "\\" and len(octal) == 3 and all(c in "01234567" for c in octal):
            out.append(int(octal, 8))
            i += 4
        else:
            out += body[i].encode("utf-8", "surrogateescape")
            i += 1
    return out.decode("utf-8", "surrogateescape")


def clean(path):
    """A path from a ---, +++ or Binary line: unquoted, without its a/ or b/ prefix."""
    path = unquote(path)
    return path[2:] if path[:2] in ("a/", "b/") else path


def stops_from_diff(top, rng):
    diff = git("-c", "core.quotepath=false", "diff", "-U0", "--no-color", "--no-ext-diff", "-M",
               *rng, cwd=top)
    stops, notes = [], []
    old = new = None
    in_header = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            old = new = None
            in_header = True
        elif line.startswith("@@"):
            in_header = False
            match = HUNK.match(line)
            if new and match:
                removed = int(match.group(1)) if match.group(1) is not None else 1
                added = int(match.group(3)) if match.group(3) is not None else 1
                stops.append((new, max(int(match.group(2)), 1), "+%d -%d" % (added, removed)))
        elif not in_header:
            continue
        elif line.startswith("rename to "):
            stops.append((unquote(line[len("rename to "):]), 1, "renamed"))
        elif line.startswith("--- "):
            old = None if line[4:] == "/dev/null" else clean(line[4:])
        elif line.startswith("+++ "):
            new = None if line[4:] == "/dev/null" else clean(line[4:])
            if new is None and old:
                notes.append("deleted: " + old)
        elif line.startswith("Binary files "):
            match = re.match(r"^Binary files (.+) and (.+) differ$", line)
            if match and match.group(2) != "/dev/null":
                stops.append((clean(match.group(2)), 1, "binary file changed"))
            elif match:
                notes.append("deleted: " + clean(match.group(1)))
    return stops, notes


def warn_range(rng):
    if len(rng) != 1 or ".." not in rng[0]:
        return
    right = rng[0].split("..")[-1].lstrip(".")
    if right in ("", "HEAD"):
        return
    end = subprocess.run(["git", "rev-parse", "--verify", "-q", right + "^{commit}"],
                         capture_output=True, text=True).stdout.strip()
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if end and end != head:
        sys.stderr.write("review-tour: warning: the range ends at %s, but HEAD is %s. The stops "
                         "point at the files on disk, so lines may not match.\n" % (right, head[:7]))


def editor():
    for name in ("nvim", "vim"):
        path = shutil.which(name)
        if not path:
            continue
        try:
            if subprocess.run([path, "--version"], capture_output=True, timeout=10).returncode == 0:
                return path
        except (OSError, subprocess.TimeoutExpired):
            continue
    if os.access("/usr/bin/vim", os.X_OK):
        return "/usr/bin/vim"
    die("no working vim or nvim")


def parse_stop(line):
    match = STOP.match(line)
    return (match.group(1), int(match.group(2)), match.group(4)) if match else (None, 0, line)


def show(top, path, line, around=6):
    full = path if os.path.isabs(path) else os.path.join(top, path)
    try:
        text = read(full).splitlines()
    except OSError:
        print("(cannot read %s)" % full)
        return
    for number in range(max(1, line - around), min(len(text), line + around) + 1):
        print("%s%5d  %s" % (">" if number == line else " ", number, text[number - 1]))


def wait_for(predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.2)
    return predicate()


def cmd_make(args):
    top, tour = where_repo()
    if alive_block(tour):
        die("a tour is open: run close first")
    rng = args.range or ["HEAD"]
    warn_range(rng)
    stops, notes = stops_from_diff(top, rng)
    if rng == ["HEAD"]:
        out = git("ls-files", "-z", "--others", "--exclude-standard", cwd=top)
        stops += [(path, 1, "new file") for path in out.split("\0") if path]
    if not stops:
        die("no changes in %s" % " ".join(rng))
    if os.path.isdir(tour):
        shutil.rmtree(tour)
    os.makedirs(tour)
    lines = ["%s:%d:1: %s" % stop for stop in stops]
    qf = os.path.join(tour, "tour.qf")
    write(qf, "\n".join(lines) + "\n")
    write(os.path.join(tour, "tour.vim"), VIM_SCRIPT)
    print("Tour file: %s (%d stops, range %s)" % (qf, len(stops), " ".join(rng)))
    for number, line in enumerate(lines, 1):
        print("%3d  %s" % (number, line))
    for note in notes:
        print("note: %s (no stop: the file is gone)" % note)
    print("Next: replace each message after 'path:line:col: ' with one plain line on what changed "
          "and why. Reorder or drop lines if that tells the story better. Then: tour.py open")
    return 0


def cmd_open(args):
    top, tour = where_repo()
    qf, script, pos = (os.path.join(tour, name) for name in ("tour.qf", "tour.vim", "pos"))
    if not os.path.exists(qf):
        die("no tour yet: run make first")
    if alive_block(tour):
        die("the tour is already open")
    if os.path.exists(pos):
        os.remove(pos)
    command = ["--", editor(), "-R", "-n", "--cmd", "set nomodeline", "-q", qf, "-S", script]
    focus = "--focus=false" if args.no_focus else "--focus=true"
    if args.session:
        out = rex("window", "new", "Review tour", "-s", args.session, "-c", top, focus, "--json",
                  *command)
        place = "a new tab \"Review tour\" in session %r" % args.session
    elif os.environ.get("REX_BLOCK"):
        out = rex("split", "-b", os.environ["REX_BLOCK"], "--split=right", "--ratio", "55",
                  "--label", "Review tour", "-c", top, focus, "--json", *command)
        place = "a split right of this pane"
    else:
        die("this agent is not in a Rex pane: pass --session NAME to open the tour as a tab there")
    block = json.loads(out)["block_ids"][0]
    write(os.path.join(tour, "session"), (args.session or os.environ["REX_BLOCK"]) + "\n")
    write(os.path.join(tour, "block"), block + "\n")
    ready = wait_for(lambda: os.path.exists(pos), 8)
    print("Opened the tour in %s (pane %s)%s." % (place, block, "" if ready else
                                                   ", but the editor has not reported yet"))
    print("Tell the operator: ]q next stop, [q previous stop, Enter on a line of the stop list "
          "jumps there, :qa closes the tour.")
    return 0


def cmd_where(args):
    top, tour = where_repo()
    pos_path = os.path.join(tour, "pos")
    if not os.path.exists(pos_path):
        die("no cursor yet: open the tour first")
    stops = [line for line in read(os.path.join(tour, "tour.qf")).splitlines() if line.strip()]
    pos = read(pos_path).splitlines() + ["", ""]
    try:
        current = int(pos[1].split()[1])
    except (IndexError, ValueError):
        current = 0
    if 1 <= current <= len(stops):
        print("Current stop: %d of %d: %s" % (current, len(stops), stops[current - 1]))
    path, line = None, 0
    if pos[0].startswith("list "):
        number = int(pos[0].split()[1])
        print("The cursor is in the stop list, on stop %d." % number)
        if 1 <= number <= len(stops):
            path, line, _ = parse_stop(stops[number - 1])
    elif pos[0].count(":") >= 2:
        path, line_text, _ = pos[0].rsplit(":", 2)
        line = int(line_text)
        print("The cursor is on %s line %d." % (path, line))
    if path:
        show(top, path, line)
    if not alive_block(tour):
        print("(The tour pane is closed: this is where the cursor was last.)")
    return 0


def cmd_go(args):
    top, tour = where_repo()
    block = alive_block(tour)
    if not block:
        die("the tour pane is closed: run open")
    target = args.stop.lower()
    if target == "next":
        ex = "cnext"
    elif target in ("prev", "previous"):
        ex = "cprevious"
    elif target.isdigit():
        ex = "cc %d" % int(target)
    else:
        die("go takes a stop number, next or prev")
    pos = os.path.join(tour, "pos")
    before = read(pos) if os.path.exists(pos) else ""
    session = tour_session(tour)
    rex("send-key", "-s", session, "-b", block, "escape")
    rex("send", "-s", session, "-b", block, ":%s | normal! zz" % ex)
    rex("send-key", "-s", session, "-b", block, "enter")
    wait_for(lambda: os.path.exists(pos) and read(pos) != before, 3)
    print("Moved the tour with :%s" % ex)
    return 0


def cmd_close(args):
    top, tour = where_repo()
    block = alive_block(tour)
    if block:
        rex("block", "close", "-s", tour_session(tour), block, tolerate=True)
    if os.path.isdir(tour) and os.path.basename(tour) == "review-tour":
        shutil.rmtree(tour)
    print("Tour closed%s." % (" (pane %s)" % block if block else ""))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Walk a diff in Vim beside Claude, in Rex.")
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make", help="write the tour from a git diff")
    make.add_argument("range", nargs="*", help="a git diff range (default HEAD)")
    make.set_defaults(func=cmd_make)
    opener = sub.add_parser("open", help="open the tour beside this pane")
    opener.add_argument("--session", help="open it as a new tab in this Rex session")
    opener.add_argument("--no-focus", action="store_true", help="keep the focus where it is")
    opener.set_defaults(func=cmd_open)
    sub.add_parser("where", help="where the cursor is").set_defaults(func=cmd_where)
    go = sub.add_parser("go", help="move the tour to a stop")
    go.add_argument("stop", help="a stop number, next or prev")
    go.set_defaults(func=cmd_go)
    sub.add_parser("close", help="close the tour").set_defaults(func=cmd_close)
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
