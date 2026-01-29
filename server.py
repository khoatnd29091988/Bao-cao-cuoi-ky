import socket
import threading
import json
import sqlite3

# --- CẤU HÌNH SERVER ---
HOST = '0.0.0.0'
PORT = 65432
DB_NAME = 'doanh_thu.db'

# --- CẤU HÌNH TÀI KHOẢN (USER & QUYỀN HẠN) ---
# 'sep': Toàn quyền (boss)
# 'nv':  Chỉ xem & chat (staff)
USERS_DB = {
    "sep": {"pass": "123456", "role": "boss", "name": "Sếp Khoa"},
    "nv":  {"pass": "123456", "role": "staff", "name": "Nhân Viên A"}
}

# Danh sách lưu các client đang tham gia chat
chat_clients = []
chat_lock = threading.Lock() 

# --- XỬ LÝ DATABASE ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS transactions
                 (id INTEGER PRIMARY KEY, date_str TEXT, student_name TEXT, 
                  class_name TEXT, school_name TEXT, fee_month INTEGER, amount REAL)''')
    conn.commit()
    conn.close()
    print(">>> Database đã sẵn sàng.")

# --- XỬ LÝ LOGIC CHAT (REAL-TIME) ---
def broadcast_chat(message, sender_conn):
    with chat_lock:
        to_remove = []
        for client in chat_clients:
            try:
                client.sendall(json.dumps({"action": "RECEIVE_CHAT", "data": message}).encode('utf-8'))
            except:
                to_remove.append(client)
        
        for dead_client in to_remove:
            if dead_client in chat_clients:
                chat_clients.remove(dead_client)

def handle_chat_connection(conn, user_name):
    print(f"--- {user_name} đã tham gia Chat ---")
    broadcast_chat(f"Server: {user_name} đã vào phòng chat.", conn)
    
    try:
        while True:
            data = conn.recv(4096)
            if not data: break
            
            req = json.loads(data.decode('utf-8'))
            if req.get('action') == 'SEND_CHAT':
                msg_content = req.get('data', '')
                full_msg = f"{user_name}: {msg_content}"
                print(f"[CHAT] {full_msg}")
                broadcast_chat(full_msg, conn)
                
    except Exception as e:
        print(f"Lỗi Chat {user_name}: {e}")
    finally:
        with chat_lock:
            if conn in chat_clients: chat_clients.remove(conn)
        broadcast_chat(f"Server: {user_name} đã thoát.", conn)
        conn.close()

# --- XỬ LÝ DATABASE REQUEST (Request-Response) ---
def process_db_request(request):
    action = request.get("action")
    payload = request.get("payload", {})
    response = {"status": "error", "message": "Unknown Action"}

    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row 
        c = conn.cursor()

        # 1. Đăng nhập (ĐÃ SỬA ĐỂ PHÂN QUYỀN)
        if action == "LOGIN":
            u_input = payload.get('user')
            p_input = payload.get('pass')
            
            if u_input in USERS_DB and USERS_DB[u_input]["pass"] == p_input:
                user_info = USERS_DB[u_input]
                response = {
                    "status": "success",
                    "role": user_info["role"],  # Trả về quyền (boss/staff)
                    "name": user_info["name"]   # Trả về tên hiển thị
                }
            else: 
                response = {"status": "fail", "message": "Sai tài khoản hoặc mật khẩu"}
            
        # 2. Thêm mới
        elif action == "ADD":
            p = payload
            c.execute('INSERT INTO transactions (date_str, student_name, class_name, school_name, fee_month, amount) VALUES (?, ?, ?, ?, ?, ?)', 
                      (p['date'], p['student'], p['class'], p['school'], p['month'], p['amount']))
            conn.commit()
            response = {"status": "success"}

        # 3. Cập nhật
        elif action == "UPDATE":
            p = payload
            c.execute('''UPDATE transactions 
                         SET date_str=?, student_name=?, class_name=?, 
                             school_name=?, fee_month=?, amount=? 
                         WHERE id=?''', 
                      (p['date'], p['student'], p['class'], p['school'], 
                       p['month'], p['amount'], p['id']))
            conn.commit()
            response = {"status": "success"}

        # 4. Xóa
        elif action == "DELETE":
            t_id = payload.get('id')
            c.execute("DELETE FROM transactions WHERE id=?", (t_id,))
            conn.commit()
            response = {"status": "success"}
            
        # 5. Lấy dữ liệu
        elif action == "GET_DATA": 
            req_year = payload.get("year")
            if req_year:
                c.execute("SELECT * FROM transactions WHERE date_str LIKE ? ORDER BY id ASC", (f"%/{req_year}",))
            else:
                c.execute("SELECT * FROM transactions ORDER BY id ASC")
            
            rows = c.fetchall()
            data_list = [dict(row) for row in rows]
            response = {"status": "success", "data": data_list}

        # 6. Lấy danh sách Năm
        elif action == "GET_YEARS":
            c.execute("SELECT DISTINCT date_str FROM transactions")
            rows = c.fetchall()
            years = set()
            for r in rows:
                try: 
                    y = r['date_str'].split('/')[-1]
                    years.add(y)
                except: pass
            sorted_years = sorted(list(years), reverse=True)
            if not sorted_years: sorted_years = ["2026"]
            response = {"status": "success", "data": sorted_years}

        # 7. Lấy gợi ý
        elif action == "GET_SUGGESTIONS":
            col_map = {"student_name": "student_name", "class_name": "class_name", "school_name": "school_name"}
            req_col = payload.get("column")
            if req_col in col_map:
                c.execute(f"SELECT DISTINCT {col_map[req_col]} FROM transactions")
                data = [r[0] for r in c.fetchall() if r[0]]
                response = {"status": "success", "data": sorted(data)}
            else:
                response = {"status": "success", "data": []}

    except Exception as e:
        print(f"Lỗi DB: {e}")
        response = {"status": "error", "message": str(e)}
    finally:
        conn.close()
    
    return response

# --- BỘ ĐIỀU PHỐI CHÍNH ---
def handle_client(conn, addr):
    try:
        data = conn.recv(4096)
        if not data: return
        
        req = json.loads(data.decode('utf-8'))
        
        if req.get("action") == "JOIN_CHAT":
            user_name = req.get("payload", {}).get("name", "Unknown")
            with chat_lock:
                chat_clients.append(conn)
            handle_chat_connection(conn, user_name)
        else:
            resp = process_db_request(req)
            conn.sendall(json.dumps(resp).encode('utf-8'))
            conn.close() 
            
    except Exception as e:
        print(f"Lỗi kết nối {addr}: {e}")
        conn.close()

def start_server():
    init_db()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen()
    print(f"[SERVER] Đang chạy tại {HOST}:{PORT} (Sẵn sàng cho Chat & DB)")
    
    while True:
        conn, addr = server.accept()
        threading.Thread(target=handle_client, args=(conn, addr)).start()

if __name__ == "__main__":
    start_server()
