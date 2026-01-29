import customtkinter as ctk
from tkinter import ttk, messagebox
import socket
import json
import threading
from datetime import datetime

# --- CẤU HÌNH KẾT NỐI ---
SERVER_IP = '127.0.0.1' 
SERVER_PORT = 65432

# --- CẤU HÌNH GIAO DIỆN ---
ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

THEME_COLOR = "#1f6aa5" 
FONT_NORMAL = ("Arial", 13)
FONT_BOLD = ("Arial", 13, "bold")
FONT_TITLE_LOGIN = ("Arial", 34, "bold") 
FONT_HEADER = ("Arial", 14, "bold")

# --- HÀM HỖ TRỢ ---
def format_vnd(value):
    try: return "{:,.0f}".format(float(value)).replace(",", ".")
    except: return "0"

def parse_vnd(text):
    try: 
        clean_text = text.replace(".", "").replace(",", "").strip()
        return float(clean_text)
    except ValueError: return 0.0

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("DOANH THU CƠ SỞ DẠY THÊM")
        self.geometry("1600x900")
        
        self.selected_id = None 
        self.chat_socket = None 
        self.chat_name = "User"
        self.user_role = "staff"  # Mặc định là staff (quyền thấp) cho an toàn
        self.running = True 

        self.container = ctk.CTkFrame(self)
        self.container.pack(fill="both", expand=True)
        
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_login_frame()

    def on_close(self):
        self.running = False
        self.destroy()

    # --- KẾT NỐI MẠNG (DB) ---
    def send_request(self, action, payload={}):
        try:
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.settimeout(3) 
            client.connect((SERVER_IP, SERVER_PORT))
            req = {"action": action, "payload": payload}
            client.sendall(json.dumps(req).encode('utf-8'))
            data = client.recv(1024 * 64) 
            client.close()
            if not data: return None
            return json.loads(data.decode('utf-8'))
        except Exception as e:
            print(f"Lỗi DB: {e}")
            return None

    # --- KẾT NỐI CHAT ---
    def connect_to_chat_server(self):
        try:
            self.chat_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.chat_socket.connect((SERVER_IP, SERVER_PORT))
            join_req = {"action": "JOIN_CHAT", "payload": {"name": self.chat_name}}
            self.chat_socket.sendall(json.dumps(join_req).encode('utf-8'))
            threading.Thread(target=self.listen_for_messages, daemon=True).start()
        except Exception as e:
            print(f"Lỗi kết nối Chat: {e}")

    def listen_for_messages(self):
        while self.running:
            try:
                if not self.chat_socket: break
                data = self.chat_socket.recv(4096)
                if not data: break
                msg_obj = json.loads(data.decode('utf-8'))
                if msg_obj.get("action") == "RECEIVE_CHAT":
                    self.after(0, lambda: self.display_chat_message(msg_obj.get("data")))
            except: break

    def send_chat_message(self, event=None):
        msg = self.entry_chat_input.get()
        if not msg: return
        try:
            req = {"action": "SEND_CHAT", "data": msg}
            self.chat_socket.sendall(json.dumps(req).encode('utf-8'))
            self.entry_chat_input.delete(0, "end")
        except: pass

    def display_chat_message(self, msg):
        self.chat_log.configure(state="normal")
        sender_name = msg.split(":")[0] if ":" in msg else ""
        tag = "staff" 
        if sender_name == self.chat_name: tag = "me"
        elif any(x in sender_name for x in ["Sếp", "Admin", "Quản lý"]): tag = "boss"
        self.chat_log.insert("end", msg + "\n", tag)
        self.chat_log.see("end")
        self.chat_log.configure(state="disabled")

    # --- LOGIN ---
    def show_login_frame(self):
        for widget in self.container.winfo_children(): widget.destroy()
        frame = ctk.CTkFrame(self.container, width=500, height=600, corner_radius=20, fg_color="white")
        frame.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(frame, text="ĐĂNG NHẬP", font=FONT_TITLE_LOGIN, text_color=THEME_COLOR).pack(pady=(50, 30))
        
        self.entry_user = ctk.CTkEntry(frame, placeholder_text="Username (sep/nv)", width=350, height=50)
        self.entry_user.pack(pady=10); self.entry_user.insert(0, "sep")
        
        self.entry_pass = ctk.CTkEntry(frame, placeholder_text="Password", show="*", width=350, height=50)
        self.entry_pass.pack(pady=10); self.entry_pass.insert(0, "123456")
        
        ctk.CTkLabel(frame, text="Tên Chat (Để trống sẽ lấy mặc định):", font=("Arial", 12)).pack(pady=(10,0))
        self.entry_chat_name = ctk.CTkEntry(frame, placeholder_text="Tên hiển thị...", width=350, height=40)
        self.entry_chat_name.pack(pady=5)

        ctk.CTkButton(frame, text="KẾT NỐI SERVER", width=350, height=50, font=FONT_BOLD, fg_color=THEME_COLOR, command=self.check_login).pack(pady=30)

    def check_login(self):
        resp = self.send_request("LOGIN", {"user": self.entry_user.get(), "pass": self.entry_pass.get()})
        if resp and resp.get("status") == "success":
            # --- LƯU QUYỀN VÀ TÊN ---
            self.user_role = resp.get("role", "staff")
            
            # Nếu user nhập tên chat thì dùng, không thì lấy từ server
            if self.entry_chat_name.get().strip():
                self.chat_name = self.entry_chat_name.get()
            else:
                self.chat_name = resp.get("name", "User")
                
            self.show_main_frame()
            self.connect_to_chat_server()
        else:
            messagebox.showerror("Lỗi", "Đăng nhập thất bại!\nTài khoản: sep / 123456\nTài khoản: nv / 123456")

    # --- MAIN FRAME ---
    def show_main_frame(self):
        for widget in self.container.winfo_children(): widget.destroy()

        top_frame = ctk.CTkFrame(self.container, height=60, fg_color=THEME_COLOR, corner_radius=0)
        top_frame.pack(fill="x", side="top")
        
        # Hiển thị Role trên tiêu đề
        role_vn = "QUẢN LÝ" if self.user_role == "boss" else "NHÂN VIÊN"
        ctk.CTkLabel(top_frame, text=f"HỆ THỐNG QUẢN LÝ - {role_vn} (User: {self.chat_name})", font=("Arial", 20, "bold"), text_color="white").place(relx=0.5, rely=0.5, anchor="center")

        main_content = ctk.CTkFrame(self.container, fg_color="transparent")
        main_content.pack(fill="both", expand=True, padx=5, pady=5)

        # === 1. TRÁI: NHẬP LIỆU ===
        left_wrapper = ctk.CTkFrame(main_content, width=380, fg_color="#F9F9F9")
        left_wrapper.pack(side="left", fill="y", padx=(0, 5))
        left_scroll = ctk.CTkScrollableFrame(left_wrapper, fg_color="transparent")
        left_scroll.pack(fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(left_scroll, text="Ngày GD:", font=FONT_BOLD).pack(anchor="w")
        self.ent_date = ctk.CTkEntry(left_scroll)
        self.ent_date.insert(0, datetime.now().strftime("%d/%m/%Y"))
        self.ent_date.pack(fill="x", pady=5)
        
        ctk.CTkLabel(left_scroll, text="Học sinh:", font=FONT_BOLD).pack(anchor="w")
        self.cb_student = ctk.CTkComboBox(left_scroll, values=[""])
        self.cb_student.set("")
        self.cb_student.pack(fill="x", pady=5)

        ctk.CTkLabel(left_scroll, text="Lớp:", font=FONT_BOLD).pack(anchor="w")
        self.cb_class = ctk.CTkComboBox(left_scroll, values=[""])
        self.cb_class.set("")
        self.cb_class.pack(fill="x", pady=5)

        ctk.CTkLabel(left_scroll, text="Trường:", font=FONT_BOLD).pack(anchor="w")
        self.cb_school = ctk.CTkComboBox(left_scroll, values=[""])
        self.cb_school.set("")
        self.cb_school.pack(fill="x", pady=5)

        ctk.CTkLabel(left_scroll, text="Tháng:", font=FONT_BOLD).pack(anchor="w")
        self.cb_fee_month = ctk.CTkComboBox(left_scroll, values=[f"Tháng {i}" for i in range(1,13)])
        self.cb_fee_month.set(f"Tháng {datetime.now().month}")
        self.cb_fee_month.pack(fill="x", pady=5)
        
        ctk.CTkLabel(left_scroll, text="Số tiền (VNĐ):", font=FONT_BOLD).pack(anchor="w")
        self.ent_amount = ctk.CTkEntry(left_scroll)
        self.ent_amount.pack(fill="x", pady=5)

        # === CÔNG CỤ (ĐÃ SỬA PHÂN QUYỀN) ===
        ctk.CTkLabel(left_scroll, text="----- CÔNG CỤ -----", text_color="gray").pack(pady=(15, 5))
        
        self.btn_add = ctk.CTkButton(left_scroll, text="Lưu & Gửi Server", fg_color="#28a745", height=45, font=FONT_BOLD, command=self.add_transaction)
        self.btn_add.pack(pady=5, fill="x")
        
        # [PHÂN QUYỀN] Khóa nút thêm nếu là nhân viên
        if self.user_role == "staff":
            self.btn_add.configure(state="disabled", fg_color="gray", text="Chế độ xem (Staff)")

        # Frame chứa nút Sửa/Xóa (Ẩn/Hiện động)
        self.action_frame = ctk.CTkFrame(left_scroll, fg_color="transparent")
        
        self.btn_update = ctk.CTkButton(self.action_frame, text="Lưu Chỉnh Sửa", fg_color="#ffc107", text_color="black", height=45, font=FONT_BOLD, command=self.update_transaction)
        self.btn_update.pack(pady=5, fill="x")
        
        self.btn_delete = ctk.CTkButton(self.action_frame, text="Xóa Dữ Liệu Này", fg_color="#dc3545", height=45, font=FONT_BOLD, command=self.delete_transaction)
        self.btn_delete.pack(pady=5, fill="x")

        # === 2. PHẢI: CHAT BOX ===
        chat_wrapper = ctk.CTkFrame(main_content, width=320, fg_color="white", border_width=2, border_color=THEME_COLOR)
        chat_wrapper.pack(side="right", fill="y", padx=(5, 0))
        ctk.CTkLabel(chat_wrapper, text="PHÒNG CHAT", font=("Arial", 16, "bold"), text_color=THEME_COLOR).pack(pady=10)
        
        self.chat_log = ctk.CTkTextbox(chat_wrapper, font=("Arial", 13), state="disabled", fg_color="#F0F3F4")
        self.chat_log.pack(fill="both", expand=True, padx=5, pady=5)
        self.chat_log._textbox.tag_config("me", foreground="#007BFF", font=FONT_BOLD)
        self.chat_log._textbox.tag_config("boss", foreground="#D32F2F", font=FONT_BOLD)
        self.chat_log._textbox.tag_config("staff", foreground="#2C3E50", font=FONT_NORMAL)

        self.entry_chat_input = ctk.CTkEntry(chat_wrapper, placeholder_text="Nhập tin nhắn...", height=35)
        self.entry_chat_input.pack(side="left", fill="x", expand=True, padx=5, pady=10)
        self.entry_chat_input.bind("<Return>", self.send_chat_message)
        ctk.CTkButton(chat_wrapper, text="Gửi", width=60, height=35, command=self.send_chat_message).pack(side="right", padx=5, pady=10)

        # === 3. GIỮA: DỮ LIỆU ===
        right_wrapper = ctk.CTkFrame(main_content, fg_color="transparent")
        right_wrapper.pack(side="left", fill="both", expand=True)

        filter_frame = ctk.CTkFrame(right_wrapper, fg_color="white", corner_radius=10)
        filter_frame.pack(fill="x", pady=(0, 10))
        
        self.btn_refresh = ctk.CTkButton(filter_frame, text="⟳ Làm mới & Hủy chọn", width=180, fg_color="#17a2b8", font=FONT_BOLD, command=self.refresh_all_data)
        self.btn_refresh.pack(side="left", padx=10, pady=5)
        
        ctk.CTkLabel(filter_frame, text="Năm:", font=FONT_BOLD).pack(side="left")
        self.cb_view_year = ctk.CTkComboBox(filter_frame, width=100, command=self.on_year_change)
        self.cb_view_year.set(str(datetime.now().year))
        self.cb_view_year.pack(side="left", padx=5)

        self.tab_view = ctk.CTkTabview(right_wrapper)
        self.tab_view.pack(fill="both", expand=True)
        for i in range(1, 13): self.tab_view.add(f"T{i}")
        self.tab_view.add("ALL")
        self.tab_view.set(f"T{datetime.now().month}")
        self.tab_view.configure(command=self.on_tab_change)

        style = ttk.Style(); style.theme_use("clam")
        style.configure("Treeview.Heading", font=FONT_BOLD, background="#E0E0E0", rowheight=35)
        style.configure("Treeview", rowheight=30)
        
        self.tree = ttk.Treeview(right_wrapper, columns=("stt", "date", "student", "class", "school", "desc", "amount"), show="headings")
        headers = ["STT", "Ngày", "Học Sinh", "Lớp", "Trường", "Nội Dung", "Số Tiền"]
        widths = [40, 100, 180, 60, 120, 150, 120]
        for col, h, w in zip(self.tree["columns"], headers, widths):
            self.tree.heading(col, text=h); self.tree.column(col, width=w)
        
        self.tree.pack(in_=self.tab_view.tab("ALL"), fill="both", expand=True)
        self.tree.bind("<Double-1>", self.on_item_double_click)

        self.summary_box = ctk.CTkTextbox(right_wrapper, height=80, fg_color="#F8F9FA"); self.summary_box.pack(pady=10, fill="x")
        self.after(1000, self.refresh_all_data)

    def refresh_all_data(self):
        self.clear_form() 
        self.reload_suggestions() 
        self.on_tab_change()     
        orig_text = self.btn_refresh.cget("text")
        self.btn_refresh.configure(text="✔ Đã cập nhật!", fg_color="#28a745")
        self.after(1000, lambda: self.btn_refresh.configure(text=orig_text, fg_color="#17a2b8"))

    def reload_suggestions(self):
        resp = self.send_request("GET_YEARS")
        if resp and resp.get("status")=="success": 
            self.cb_view_year.configure(values=resp.get("data"))
        
        for col, cb in [("student_name", self.cb_student), ("class_name", self.cb_class), ("school_name", self.cb_school)]:
            resp = self.send_request("GET_SUGGESTIONS", {"column": col})
            if resp and resp.get("status")=="success": 
                vals = [v for v in resp.get("data", []) if v]
                cb.configure(values=vals)

    def on_year_change(self, choice): self.on_tab_change()

    def on_tab_change(self):
        tab = self.tab_view.get()
        self.tree.pack(in_=self.tab_view.tab(tab), fill="both", expand=True, padx=5, pady=5)
        resp = self.send_request("GET_DATA", {"tab": tab, "year": self.cb_view_year.get()})
        
        for i in self.tree.get_children(): self.tree.delete(i)
        
        if not resp or resp.get("status") != "success": return
        
        total = 0; monthly_stats = {i:0 for i in range(1,13)}
        
        for idx, row in enumerate(resp.get("data", []), 1):
            m = row['fee_month']; amt = row['amount']; monthly_stats[m] += amt
            if (tab == "ALL") or (str(m) == tab.replace("T","")):
                self.tree.insert("", "end", iid=row['id'], values=(idx, row['date_str'], row['student_name'], row['class_name'], row['school_name'], f"HP T{m}", format_vnd(amt)))
                if tab != "ALL": total += amt

        self.summary_box.configure(state="normal"); self.summary_box.delete("1.0", "end")
        if tab != "ALL": self.summary_box.insert("end", f"TỔNG {tab}: {format_vnd(total)} VNĐ")
        else: self.summary_box.insert("end", f"TỔNG CẢ NĂM: {format_vnd(sum(monthly_stats.values()))} VNĐ")
        self.summary_box.configure(state="disabled")

    def get_form_data(self):
        try: fm = int(self.cb_fee_month.get().replace("Tháng ", ""))
        except: fm = datetime.now().month
        return {"date": self.ent_date.get(), "student": self.cb_student.get(), "class": self.cb_class.get(), "school": self.cb_school.get(), "month": fm, "amount": parse_vnd(self.ent_amount.get())}

    def add_transaction(self):
        # Kiểm tra thêm 1 lần nữa ở logic
        if self.user_role == "staff": return 
        if self.send_request("ADD", self.get_form_data()): 
            self.refresh_all_data()

    def update_transaction(self):
        if not self.selected_id: return
        if self.user_role == "staff": return
        d = self.get_form_data()
        d["id"] = self.selected_id
        
        if messagebox.askyesno("Xác nhận", "Lưu thay đổi cho dòng này?"):
            resp = self.send_request("UPDATE", d)
            if resp and resp.get("status") == "success":
                messagebox.showinfo("OK", "Đã cập nhật thành công!")
                self.refresh_all_data()
            else:
                messagebox.showerror("Lỗi", "Server lỗi hoặc không phản hồi!")

    def delete_transaction(self):
        if not self.selected_id: return
        if self.user_role == "staff": return
        if messagebox.askyesno("Xóa", "Bạn chắc chắn muốn xóa dòng này?"):
            resp = self.send_request("DELETE", {"id": self.selected_id})
            if resp and resp.get("status") == "success":
                messagebox.showinfo("OK", "Đã xóa thành công!")
                self.refresh_all_data()
            else:
                messagebox.showerror("Lỗi", "Server lỗi hoặc không phản hồi!")

    def on_item_double_click(self, event):
        sel = self.tree.selection()
        if not sel: return
        self.selected_id = sel[0]
        val = self.tree.item(sel, "values")
        
        # Đổ dữ liệu
        self.ent_date.delete(0,'end'); self.ent_date.insert(0, val[1])
        self.cb_student.set(val[2])
        self.cb_class.set(val[3])
        self.cb_school.set(val[4])
        try:
            thang = val[5].split("T")[-1]
            self.cb_fee_month.set(f"Tháng {thang}")
        except: pass
        raw_money = str(val[6]).replace(".", "").replace(",", "").strip()
        self.ent_amount.delete(0,'end'); self.ent_amount.insert(0, raw_money)
        
        # [PHÂN QUYỀN] Xử lý hiển thị nút
        self.btn_add.pack_forget() # Luôn ẩn nút thêm
        
        if self.user_role == "boss":
            self.action_frame.pack(fill="x", pady=5) # Hiện nút sửa xóa
        else:
            # Nếu là nhân viên, không hiện gì cả (chỉ xem thông tin trên ô nhập liệu)
            pass

    def clear_form(self):
        self.selected_id = None
        self.ent_amount.delete(0,'end')
        self.cb_student.set("")
        self.cb_class.set("")
        self.cb_school.set("")
        
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())
        
        self.action_frame.pack_forget() # Ẩn nút sửa xóa
        self.btn_add.pack(pady=5, fill="x") # Hiện nút thêm

        # [PHÂN QUYỀN] Reset lại trạng thái nút Thêm khi làm mới
        if self.user_role == "staff":
            self.btn_add.configure(state="disabled", fg_color="gray", text="Chế độ xem (Staff)")
        else:
            self.btn_add.configure(state="normal", fg_color="#28a745", text="Lưu & Gửi Server")

if __name__ == "__main__":
    app = App()
    app.mainloop()
