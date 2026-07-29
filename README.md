import tkinter as tk
from tkinter import ttk
import copy
import time
import subprocess
import re
import threading
导入 os

# ===================== 配置区 =====================
PIKAFISH_PATH = "C:/PYCHARM/PythonProject/pikafish.exe"  # 修改为你的引擎路径
CELL_SIZE = 60
MARGIN = 40
WIDTH = MARGIN * 2 + CELL_SIZE * 9
HEIGHT = MARGIN * 2 + CELL_SIZE * 10

# 棋子中文映射
CHESS_TO_CN = {
    'K': '帅', 'A': '仕', 'B': '相', 'R': '车', 'N': '马', 'C': '炮', 'P': '兵',
    'k': '将', 'a': '士', 'b': '象', 'r': '车', 'n': '马', 'c': '炮', 'p': '卒',
    ' ': ' '
}

# 初始棋盘：board[0]=黑方底线(最上)，board[9]=红方底线(最下)
INIT_BOARD = [
    ['r', 'n', 'b', 'a', 'k', 'a', 'b', 'n', 'r'],
    [' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '],
    [' ', 'c', ' ', ' ', ' ', ' ', ' ', 'c', ' '],
    ['p', ' ', 'p', ' ', 'p', ' ', 'p', ' ', 'p'],
    [' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '],
    [' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '],
    ['P', ' ', 'P', ' ', 'P', ' ', 'P', ' ', 'P'],
    [' ', 'C', ' ', ' ', ' ', ' ', ' ', 'C', ' '],
    [' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '],
    ['R', 'N', 'B', 'A', 'K', 'A', 'B', 'N', 'R'],
]

class ChessGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("中国象棋 - 人机对战版")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#DEB887")
        self.canvas.pack()

        # 游戏状态
        self.board = copy.deepcopy(INIT_BOARD)
        self.current_player = "红"
        self.selected = None
        self.game_over = False
        self.move_list = []
        self.mode = "人机"
        self.ai_thinking = False
        self.engine_proc = None

        # AI难度配置
        self.difficulty_levels = {"入门": 6, "普通": 10, "大师": 15}
        self.current_difficulty = "普通"
        self.current_depth = self.difficulty_levels[self.current_difficulty]

        # 状态栏
        self.status_var = tk.StringVar(value="人机模式 | 难度：普通 | 红方先行，请走棋")
        tk.Label(root, textvariable=self.status_var, font=("微软雅黑",12)).pack(pady=3)

        # 第一行按钮：模式切换 + 重开
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=3)
        tk.Button(btn_frame, text="双人对战", command=lambda: self.switch_mode("双人"), width=12).grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="人机对战", command=lambda: self.switch_mode("人机"), width=12).grid(row=0, column=1, padx=5)
        tk.Button(btn_frame, text="重新开始", command=self.restart_game, width=12).grid(row=0, column=2, padx=5)

        # 第二行：难度选择 + 保存棋谱
        opt_frame = tk.Frame(root)
        opt_frame.pack(pady=3)
        tk.Label(opt_frame, text="AI难度：", font=("微软雅黑",10)).grid(row=0, column=0)
        self.difficulty_combo = ttk.Combobox(
            opt_frame,
            values=list(self.difficulty_levels.keys()),
            state="readonly",
            width=8
        )
        self.difficulty_combo.set(self.current_difficulty)
        self.difficulty_combo.grid(row=0, column=1, padx=5)
        self.difficulty_combo.bind("<<ComboboxSelected>>", self.on_difficulty_change)

        tk.Button(opt_frame, text="保存棋谱", command=self.save_record, width=10).grid(row=0, column=2, padx=15)

        self.canvas.bind("<Button-1>", self.on_click)
        self.draw_all()

    # ========== 绘制棋盘棋子 ==========
    def draw_board(self):
        self.canvas.delete("board")
        for c in range(9):
            x = MARGIN + c * CELL_SIZE
            self.canvas.create_line(x, MARGIN, x, MARGIN+9*CELL_SIZE, tags="board")
        for r in range(10):
            y = MARGIN + r * CELL_SIZE
            self.canvas.create_line(MARGIN, y, MARGIN+8*CELL_SIZE, y, tags="board")
        self.canvas.create_text(MARGIN+4*CELL_SIZE, MARGIN+4.5*CELL_SIZE,
                                text="楚河      汉界", font=("微软雅黑",16), tags="board")
        # 九宫斜线
        self.canvas.create_line(MARGIN+3*CELL_SIZE, MARGIN, MARGIN+5*CELL_SIZE, MARGIN+2*CELL_SIZE, tags="board")
        self.canvas.create_line(MARGIN+5*CELL_SIZE, MARGIN, MARGIN+3*CELL_SIZE, MARGIN+2*CELL_SIZE, tags="board")
        self.canvas.create_line(MARGIN+3*CELL_SIZE, MARGIN+7*CELL_SIZE, MARGIN+5*CELL_SIZE, MARGIN+9*CELL_SIZE, tags="board")
        self.canvas.create_line(MARGIN+5*CELL_SIZE, MARGIN+7*CELL_SIZE, MARGIN+3*CELL_SIZE, MARGIN+9*CELL_SIZE, tags="board")

    def draw_pieces(self):
        self.canvas.delete("piece")
        for r in range(10):
            for c in range(9):
                ch = self.board[r][c]
                if ch == ' ': continue
                x = MARGIN + c*CELL_SIZE
                y = MARGIN + r*CELL_SIZE
                color = "red" if ch.isupper() else "black"
                cn_char = CHESS_TO_CN[ch]
                self.canvas.create_oval(x-25,y-25,x+25,y+25,
                                        fill="#FFF8DC", outline=color, width=2, tags="piece")
                self.canvas.create_text(x,y, text=cn_char, fill=color,
                                        font=("微软雅黑",18,"bold"), tags="piece")
        if self.selected:
            sr, sc = self.selected
            x = MARGIN + sc*CELL_SIZE
            y = MARGIN + sr*CELL_SIZE
            self.canvas.create_oval(x-28,y-28,x+28,y+28, outline="green", width=3, tags="piece")

    def draw_all(self):
        self.draw_board()
        self.draw_pieces()

    # ========== 阵营判断 ==========
    def is_red(self, chess): return chess.isupper()
    def is_black(self, chess): return chess.islower()

    # ========== 走棋规则校验 ==========
    def check_move(self, brd, r1,c1,r2,c2):
        chess = brd[r1][c1]
        target = brd[r2][c2]
        if chess == ' ': return False
        if (self.is_red(chess) and self.is_red(target)) or (self.is_black(chess) and self.is_black(target)):
            return False
        dr, dc = r2-r1, c2-c1
        ch_lower = chess.lower()

        # 将/帅
        if ch_lower == 'k':
            if not (3 <= c2 <= 5): return False
            if self.is_red(chess) and not (7 <= r2 <= 9): return False
            if self.is_black(chess) and not (0 <= r2 <= 2): return False
            if abs(dr)+abs(dc) != 1: return False
            # 将帅对面
            if target.lower() == 'k' and c1 == c2:
                for rr in range(min(r1,r2)+1, max(r1,r2)):
                    if brd[rr][c1] != ' ': break
                else: return False
            return True
        # 士/仕
        if ch_lower == 'a':
            if not (3 <= c2 <= 5): return False
            if self.is_red(chess) and not (7 <= r2 <= 9): return False
            if self.is_black(chess) and not (0 <= r2 <= 2): return False
            return abs(dr)==1 and abs(dc)==1
        # 相/象
        if ch_lower == 'b':
            if self.is_red(chess) and r2 < 5: return False
            if self.is_black(chess) and r2 > 4: return False
            if not (abs(dr)==2 and abs(dc)==2): return False
            return brd[r1+dr//2][c1+dc//2] == ' '
        # 马
        if ch_lower == 'n':
            if not ((abs(dr)==2 and abs(dc)==1) or (abs(dr)==1 and abs(dc)==2)):
                return False
            if abs(dr)==2: br, bc = r1+dr//2, c1
            else: br, bc = r1, c1+dc//2
            return brd[br][bc] == ' '
        # 车
        if ch_lower == 'r':
            if dr!=0 and dc!=0: return False
            if dr == 0:
                step = 1 if dc>0 else -1
                for cc in range(c1+step, c2, step):
                    if brd[r1][cc] != ' ': return False
            else:
                step = 1 if dr>0 else -1
                for rr in range(r1+step, r2, step):
                    if brd[rr][c1] != ' ': return False
            return True
        # 炮
        if ch_lower == 'c':
            if dr!=0 and dc!=0: return False
            block = 0
            if dr == 0:
                step = 1 if dc>0 else -1
                for cc in range(c1+step, c2, step):
                    if brd[r1][cc] != ' ': block +=1
            else:
                step = 1 if dr>0 else -1
                for rr in range(r1+step, r2, step):
                    if brd[rr][c1] != ' ': block +=1
            return block == 0 if target == ' ' else block == 1
        # 兵/卒
        if ch_lower == 'p':
            if self.is_red(chess):
                if dr == 1: return False
                if r1 >= 5 and dc != 0: return False
            else:
                if dr == -1: return False
                if r1 <= 4 and dc != 0: return False
            return abs(dr)+abs(dc) == 1
        return False

    # ========== 将军/将死判定 ==========
    def find_king(self, brd, color):
        target = 'K' if color=="红" else 'k'
        for r in range(10):
            for c in range(9):
                if brd[r][c] == target:
                    return (r,c)
        return None

    def is_check(self, brd, color):
        kr, kc = self.find_king(brd, color)
        if kr is None: return False
        oppo = "黑" if color=="红" else "红"
        for r in range(10):
            for c in range(9):
                ch = brd[r][c]
                if ch == ' ': continue
                if (oppo=="红" and self.is_red(ch)) or (oppo=="黑" and self.is_black(ch)):
                    if self.check_move(brd, r,c, kr,kc):
                        return True
        return False

    def is_checkmate(self, color):
        if not self.is_check(self.board, color):
            return False
        for r1 in range(10):
            for c1 in range(9):
                ch = self.board[r1][c1]
                if ch == ' ': continue
                if (color=="红" and not self.is_red(ch)) or (color=="黑" and not self.is_black(ch)):
                    continue
                for r2 in range(10):
                    for c2 in range(9):
                        if self.check_move(self.board, r1,c1,r2,c2):
                            tmp = copy.deepcopy(self.board)
                            tmp[r2][c2] = tmp[r1][c1]
                            tmp[r1][c1] = ' '
                            if not self.is_check(tmp, color):
                                return False
        return True

    # ========== 保存棋谱（升级：手动触发+信息更全） ==========
    def save_record(self):
        with open("chess_record.txt","w",encoding="utf-8") as f:
            f.write("==== 中国象棋对局棋谱 ====\n")
            f.write(f"对局模式：{self.mode}模式\n")
            if self.mode == "人机":
                f.write(f"AI难度：{self.current_difficulty}\n")
            f.write(f"记录时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"已走步数：{len(self.move_list)}\n")
            f.write("-" * 30 + "\n\n")
            for idx, step in enumerate(self.move_list, 1):
                f.write(f"{idx:2d}. {step}\n")
        self.status_var.set("棋谱已保存至 chess_record.txt")

    # ========== 难度切换事件 ==========
    def on_difficulty_change(self, event):
        self.current_difficulty = self.difficulty_combo.get()
        self.current_depth = self.difficulty_levels[self.current_difficulty]
        self.status_var.set(f"已切换为【{self.current_difficulty}】难度")

    # ========== FEN生成 ==========
    def board_to_fen(self, turn='b'):
        rows = []
        for row in self.board:
            empty = 0
            fen_row = ""
            for ch in row:
                if ch == ' ':
                    empty += 1
                else:
                    if empty > 0:
                        fen_row += str(empty)
                        empty = 0
                    fen_row += ch
            if empty > 0:
                fen_row += str(empty)
            rows.append(fen_row)
        fen_str = f"{ '/'.join(rows) } {turn} - - 0 1"
        return fen_str

    # ========== 引擎招法坐标转换 ==========
    def engine_move_to_pos(self, move_str):
        def to_pos(s):
            col = ord(s[0]) - ord('a')
            eng_row = int(s[1])
            our_row = 9 - eng_row
            return our_row, col
        r1,c1 = to_pos(move_str[:2])
        r2,c2 = to_pos(move_str[2:])
        return r1,c1,r2,c2

    # ========== Pikafish引擎控制 ==========
    def start_engine(self):
        if self.engine_proc:
            return True
        try:
            work_dir = os.path.dirname(PIKAFISH_PATH)
            self.engine_proc = subprocess.Popen(
                PIKAFISH_PATH,
                cwd=work_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            self.engine_proc.stdin.write("uci\n")
            self.engine_proc.stdin.flush()
            while True:
                line = self.engine_proc.stdout.readline()
                if not line: break
                if "uciok" in line: break
            return True
        except Exception as e:
            self.status_var.set(f"引擎启动失败：{str(e)}")
            return False

    def stop_engine(self):
        if self.engine_proc:
            try:
                self.engine_proc.terminate()
                self.engine_proc.wait(timeout=2)
            except:
                pass
            self.engine_proc = None

    def get_engine_bestmove(self, fen):
        if not self.engine_proc:
            return None
        self.engine_proc.stdin.write(f"position fen {fen}\n")
        self.engine_proc.stdin.write(f"go depth {self.current_depth}\n")
        self.engine_proc.stdin.flush()
        best_move = None
        timeout = time.time() + 20
        while time.time() < timeout:
            line = self.engine_proc.stdout.readline()
            if not line: continue
            if "bestmove" in line:
                match = re.search(r"bestmove (\w+)", line)
                if match:
                    best_move = match.group(1)
                break
        return best_move

    # ========== AI异步落子 ==========
    def ai_move_async(self):
        if self.game_over or self.ai_thinking:
            return
        self.ai_thinking = True
        self.status_var.set(f"AI思考中（{self.current_difficulty}难度）...")
        self.selected = None
        self.draw_all()

        def run():
            if not self.engine_proc:
                if not self.start_engine():
                    self.root.after(0, lambda: self.status_var.set("引擎启动失败，请检查路径"))
                    self.ai_thinking = False
                    return
            fen = self.board_to_fen(turn='b')
            move = self.get_engine_bestmove(fen)
            self.root.after(0, lambda: self.ai_move_finish(move))

        threading.Thread(target=run, daemon=True).start()

    def ai_move_finish(self, eng_move):
        self.ai_thinking = False
        if not eng_move or eng_move == "(none)":
            self.status_var.set("AI无法算出招法，请检查引擎")
            self.game_over = True
            self.save_record()
            return

        r1,c1,r2,c2 = self.engine_move_to_pos(eng_move)
        chess = self.board[r1][c1]
        cn_chess = CHESS_TO_CN[chess]
        move_desc = f"AI(黑): {cn_chess} ({r1},{c1})→({r2},{c2})"
        self.move_list.append(move_desc)
        self.board[r2][c2] = chess
        self.board[r1][c1] = ' '

        if self.is_checkmate("红"):
            self.game_over = True
            self.status_var.set("黑方(AI)胜利！将死红方")
            self.save_record()
        else:
            if self.is_check(self.board, "红"):
                self.status_var.set("红方被将军！轮到你走棋")
            else:
                self.status_var.set("轮到红方走棋")
            self.current_player = "红"
        self.draw_all()

    # ========== 鼠标点击落子 ==========
    def on_click(self, event):
        if self.game_over or self.ai_thinking:
            return
        if self.mode == "人机" and self.current_player == "黑":
            return

        c = round((event.x - MARGIN)/CELL_SIZE)
        r = round((event.y - MARGIN)/CELL_SIZE)
        if not (0<=r<10 and 0<=c<9):
            self.selected = None
            self.draw_all()
            return

        clicked = self.board[r][c]
        if self.selected is None:
            if clicked == ' ': return
            belong_red = self.is_red(clicked)
            if (self.current_player=="红" and not belong_red) or (self.current_player=="黑" and belong_red):
                return
            self.selected = (r,c)
            self.draw_all()
        else:
            r1,c1 = self.selected
            if r1 == r and c1 == c:
                self.selected = None
                self.draw_all()
                return
            if self.check_move(self.board, r1,c1,r,c):
                # 禁止送将
                tmp = copy.deepcopy(self.board)
                tmp[r][c] = tmp[r1][c1]
                tmp[r1][c1] = ' '
                if self.is_check(tmp, self.current_player):
                    self.status_var.set("违规！不能送将")
                    self.selected = None
                    self.draw_all()
                    return

                ch = self.board[r1][c1]
                cn_ch = CHESS_TO_CN[ch]
                if self.mode=="人机":
                    move_desc = f"玩家(红): {cn_ch} ({r1},{c1})→({r},{c})"
    否则：
                    move_desc = f"{self.current_player}: {cn_ch} ({r1},{c1})→({r},{c})"
                self.move_list.append(move_desc)
                self.board[r][c] = self.board[r1][c1]
                self.board[r1][c1] = ' '

                oppo = "黑" if self.current_player=="红" else "红"
                if self.is_checkmate(oppo):
                    self.game_over = True
                    self.status_var.set(f"{self.current_player}方胜利！将死对方")
                    self.save_record()
    否则：
                    self.current_player = oppo
                    if self.is_check(self.board, oppo):
                        self.status_var.set(f"{oppo}方被将军！轮到{oppo}走棋")
    否则：
                        self.status_var.set(f"轮到{oppo}方走棋")
    如果 self.mode == "人机" 且 self.current_player == "黑" 且 not self.game_over:
                        self.draw_all()
                        self.root.after(200, self.ai_move_async)
                        return
            self.selected = None
            self.draw_all()

    # ========== 模式切换 & 重开 ==========
    def switch_mode(self, new_mode):
        if self.mode == new_mode:
            return
        self.mode = new_mode
        self.stop_engine()
        self.restart_game()

    def restart_game(self):
        self.stop_engine()
        self.board = copy.deepcopy(INIT_BOARD)
        self.current_player = "红"
        self.selected = None
        self.game_over = False
        self.move_list = []
        self.ai_thinking = False
        self.status_var.set(f"{self.mode}模式 | 难度：{self.current_difficulty} | 红方先行，请走棋")
        self.draw_all()

    # ========== 窗口关闭清理 ==========
    def on_close(self):
        self.stop_engine()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ChessGUI(root)
    root.mainloop()
