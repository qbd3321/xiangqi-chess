import requests
import re
import subprocess
import time

# ===================== 配置区 =====================
PIKAFISH_PATH = "C:/PYCHARM/PythonProject/pikafish.exe"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "deepseek-r1:1.5b"
TEMP = 0.1
ENGINE_DEPTH = 10
MAX_COMMENT_LEN = 180
# ==================================================

# 初始棋盘：行0=黑底线，行9=红底线
init_board = [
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

piece_map = {
    'R': '车', 'N': '马', 'B': '相', 'A': '士', 'K': '帅', 'C': '炮', 'P': '兵',
    'r': '车', 'n': '马', 'b': '象', 'a': '士', 'k': '将', 'c': '炮', 'p': '卒', ' ': '·'
}

# 坐标转换（引擎行翻转修复）
def engine2pos(eng_str: str):
    col_char = eng_str[0]
    eng_row = int(eng_str[1])
    col = ord(col_char) - ord('a')
    our_row = 9 - eng_row
    return our_row, col

def pos2engine(r: int, c: int):
    col_char = chr(c + ord('a'))
    eng_row = 9 - r
    return f"{col_char}{eng_row}"

def move_engine2human(move_str: str):
    src = move_str[:2]
    dst = move_str[2:]
    sr, sc = engine2pos(src)
    dr, dc = engine2pos(dst)
    return f"{sr},{sc}>{dr},{dc}"

# 棋盘打印
def print_board(board):
    print("\n   0  1  2  3  4  5  6  7  8")
    for idx, row in enumerate(board):
        print(f"{idx:2d} {' '.join([piece_map[c] for c in row])}")

def move_board(board, human_move: str) -> bool:
    try:
        src, dst = human_move.split(">")
        sr, sc = map(int, src.split(","))
        dr, dc = map(int, dst.split(","))
        piece = board[sr][sc]
        if piece == " ":
            return False
        board[dr][dc] = piece
        board[sr][sc] = " "
        return True
    except Exception:
        return False

# 修正FEN生成
def board_to_fen(board, turn='b') -> str:
    rows = []
    for row in board:
        empty = 0
        fen_row = ""
        for ch in row:
            if ch == " ":
                empty += 1
            else:
                if empty > 0:
                    fen_row += str(empty)
                    empty = 0
                fen_row += ch
        if empty > 0:
            fen_row += str(empty)
        rows.append(fen_row)
    fen_body = "/".join(rows)
    return f"{fen_body} {turn} - - 0 1"

# 启动引擎，增加中国象棋协议声明
def start_engine():
    try:
        proc = subprocess.Popen(
            PIKAFISH_PATH,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
    except FileNotFoundError:
        print(f"❌ 找不到引擎文件：{PIKAFISH_PATH}")
        exit(1)

    proc.stdin.write("uci\n")
    proc.stdin.flush()
    time.sleep(0.3)
    # 关键：声明使用中国象棋变种
    proc.stdin.write("setoption name UCI_Variant value xiangqi\n")
    proc.stdin.flush()

    # 等待uciok
    while True:
        line = proc.stdout.readline()
        if not line:
            break
        if "uciok" in line:
            break
    return proc

# 改进读取逻辑，循环读取全部输出
def get_engine_bestmove(proc, fen: str, depth: int):
    proc.stdin.write(f"position fen {fen}\n")
    proc.stdin.write(f"go depth {depth}\n")
    proc.stdin.flush()
    best_move = None
    timeout = time.time() + 10  # 10秒超时
    while time.time() < timeout:
        line = proc.stdout.readline()
        if not line:
            continue
        if "bestmove" in line:
            match = re.search(r"bestmove (\w+)", line)
            if match:
                best_move = match.group(1)
            break
    return best_move

# 招法点评
def get_comment(board, move_text: str):
    board_text = ""
    for i, r in enumerate(board):
        board_text += f"{i}:{''.join(r)}\n"
    prompt = f"""
当前中国象棋棋盘（行0~9，列0~8）：
{board_text}
刚刚走出招法：{move_text}
你是象棋教练，简短分析这步棋意图，进攻/防守/牵制/抢先，控制在{MAX_COMMENT_LEN}字以内，直接输出点评。
"""
    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "options": {"temperature": TEMP, "num_ctx": 1536},
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=45)
        data = resp.json()
        raw = data["message"]["content"].strip()
        clean = re.sub(r'.*?', '', raw, flags=re.DOTALL)
        return clean.strip()
    except Exception as e:
        return f"解说获取失败：{str(e)}"

def main():
    print("===== Pikafish象棋引擎 + DeepSeek-R1:1.5B 中国象棋 =====")
    print("【你执红方】输入格式示例：7,1>4,1  | quit 退出")
    board = [r.copy() for r in init_board]
    engine = start_engine()
    print("✅ Pikafish引擎启动成功")

    try:
        while True:
            print_board(board)
            user_input = input("\n你的走棋 > ").strip()
            if user_input.lower() == "quit":
                print("对局结束！")
                break

            if not move_board(board, user_input):
                print("❌ 格式错误或起点无棋子！")
                continue

            print("\n💡 DeepSeek-R1 点评你的招法：")
            print(get_comment(board, user_input))

            print("\n♟️ Pikafish思考中...")
            fen = board_to_fen(board, turn='b')
            eng_move_raw = get_engine_bestmove(engine, fen, ENGINE_DEPTH)

            if eng_move_raw is None or eng_move_raw == "(none)":
                print("❌ 引擎未能算出招法，请确认Pikafish版本支持xiangqi UCI！")
                break

            ai_human_move = move_engine2human(eng_move_raw)
            print(f"🤖 AI(黑方)走棋：{ai_human_move}")
            if not move_board(board, ai_human_move):
                print(f"⚠️ 引擎招法执行失败 {ai_human_move}")
                break

            print("\n💡 DeepSeek-R1 点评AI招法：")
            print(get_comment(board, ai_human_move))

    finally:
        engine.terminate()
        print("\nPikafish引擎已关闭")

if __name__ == "__main__":
    main()