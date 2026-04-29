import sqlite3
import re
from datetime import datetime
import hashlib
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter.font import Font as TkFont

class Database:
    def __init__(self, db_name="hospital.db"):
        self.conn = sqlite3.connect(db_name)
        self.conn.execute("PRAGMA foreign_keys = ON")  
        self.cursor = self.conn.cursor()
        self.create_tables()
    
    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                age INTEGER CHECK(age > 0 AND age < 120),
                phone TEXT NOT NULL,
                doctor_number TEXT UNIQUE NOT NULL,
                specialty TEXT NOT NULL,
                password TEXT NOT NULL
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                age INTEGER CHECK(age > 0 AND age < 120),
                phone TEXT,
                patient_number TEXT UNIQUE NOT NULL,
                disease TEXT NOT NULL,
                doctor_id INTEGER,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id)
                    ON DELETE SET NULL
                    ON UPDATE CASCADE
            )
        """)

        self.conn.commit()

    
    def get_next_doctor_number(self):
        self.cursor.execute("SELECT doctor_number FROM doctors ORDER BY id DESC LIMIT 1")
        last = self.cursor.fetchone()
        if last:
            num = int(last[0][1:]) + 1
        else:
            num = 1001
        return f"D{num}"

    def get_next_patient_number(self):
        self.cursor.execute("SELECT patient_number FROM patients ORDER BY id DESC LIMIT 1")
        last = self.cursor.fetchone()
        if last:
            num = int(last[0][1:]) + 1
        else:
            num = 2001
        return f"P{num}"

    def close(self):
        self.conn.close()

class Person:
    """Base class for Person with validation methods"""
    
    def __init__(self, person_id, name, email, age, phone):
        self.id = person_id
        self.name = name
        self.email = email
        self.age = age
        self.phone = phone
    
    def validate_email(self):
        """Validate email using regular expression"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, self.email) is not None
    
    def validate_phone(self):
        """Validate phone using regular expression"""
        pattern = r'^(\+?\d{1,3}[-.\s]?)?\d{9,10}$'
        return re.match(pattern, self.phone) is not None
    
    def validate_name(self):
        """Validate name using regular expression"""
        pattern = r'^[a-zA-Z\s]{2,50}$'
        return re.match(pattern, self.name) is not None
    
    def display_info(self):
        """Display person information"""
        return f"ID: {self.id}, Name: {self.name}, Email: {self.email}, Age: {self.age}, Phone: {self.phone}"
    def validate_age(self):
        try:
            age = int(self.age)
            return 0 < age < 120
        except:
            return False

    def validate_all(self):
        errors = []

        if not self.name or len(self.name.strip()) < 2:
            errors.append("Name must contain at least 2 characters.")

        if not self.validate_email():
            errors.append("Invalid email address.")

        if not self.validate_age():
            errors.append("Age must be between 1 and 119.")

        if not self.validate_phone():
            errors.append("Invalid phone number.")

        return len(errors) == 0, errors


class Doctor(Person):
    """Doctor class inheriting from Person"""
    
    def __init__(self, person_id, name, email, age, phone, doctor_number, specialty, password=""):
        super().__init__(person_id, name, email, age, phone)
        self.doctor_number = doctor_number
        self.specialty = specialty
        self.password = password
    
    def hash_password(self, password):
        """Hash password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def display_info(self):
        """Display doctor information"""
        return f"{super().display_info()}, Doctor#: {self.doctor_number}, Specialty: {self.specialty}"
    
    def add_to_db(self, db):
        is_valid, errors = self.validate_all()
        if not is_valid:
            return False, "\n".join(errors)

        if not self.password or len(self.password) < 6:
            return False, "Password must be at least 6 characters long."

        try:
            hashed_pw = self.hash_password(self.password)
            db.cursor.execute("""
                INSERT INTO doctors 
                (name, email, age, phone, doctor_number, specialty, password)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                self.name,
                self.email,
                self.age,
                self.phone,
                self.doctor_number,
                self.specialty,
                hashed_pw
            ))
            db.conn.commit()
            return True, "Doctor added successfully."
        except sqlite3.IntegrityError as e:
            if "email" in str(e):
                return False, "Email already exists."
            if "doctor_number" in str(e):
                return False, "Doctor number already exists."
            return False, "Database error occurred."

    def get_patient_count(self, db, doctor_id):
        db.cursor.execute(
            "SELECT COUNT(*) FROM patients WHERE doctor_id = ?",
            (doctor_id,)
        )
        return db.cursor.fetchone()[0]

    def get_all(self, db):
        """Get all doctors"""
        db.cursor.execute('SELECT * FROM doctors')
        return db.cursor.fetchall()
    
    def search_by_specialty(self, db, specialty):
        """Search doctors by specialty"""
        db.cursor.execute('SELECT * FROM doctors WHERE specialty LIKE ?', (f'%{specialty}%',))
        return db.cursor.fetchall()
    
    def get_by_id(self, db, doctor_id):
        """Get doctor by ID"""
        db.cursor.execute('SELECT * FROM doctors WHERE id = ?', (doctor_id,))
        return db.cursor.fetchone()
    
    def update(self, db, doctor_id, name, email, age, phone, specialty):
        """Update doctor information"""
        temp_doctor = Doctor(doctor_id, name, email, age, phone, "", specialty, "")
        is_valid, errors = temp_doctor.validate_all()
        if not is_valid:
            return False, "\n".join(errors)
        
        try:
            db.cursor.execute('''
                UPDATE doctors SET name=?, email=?, age=?, phone=?, specialty=?
                WHERE id=?
            ''', (name, email, age, phone, specialty, doctor_id))
            db.conn.commit()
            return True, "Doctor updated successfully!"
        except sqlite3.IntegrityError as e:
            if "email" in str(e):
                return False, "Email already exists."
            return False, f"Error: {str(e)}"
    
    def delete(self, db, doctor_id):
        """Delete doctor"""
        db.cursor.execute('DELETE FROM doctors WHERE id=?', (doctor_id,))
        db.conn.commit()
        return True, "Doctor deleted successfully!"
    
    def login(self, db, doctor_number, password):
        """Doctor login"""
        hashed_pw = self.hash_password(password)
        db.cursor.execute('SELECT * FROM doctors WHERE doctor_number=? AND password=?', 
                         (doctor_number, hashed_pw))
        return db.cursor.fetchone()
    

class Patient(Person):
    """Patient class inheriting from Person"""
    
    def __init__(self, person_id, name, email, age, phone, patient_number, disease, doctor_id=None):
        super().__init__(person_id, name, email, age, phone)
        self.patient_number = patient_number
        self.disease = disease
        self.doctor_id = doctor_id
    
    def display_info(self):
        """Display patient information"""
        return f"{super().display_info()}, Patient#: {self.patient_number}, Disease: {self.disease}, Doctor ID: {self.doctor_id}"
    
    def add_to_db(self, db):
        """Add patient to database"""
        is_valid, errors = self.validate_all()
        if not is_valid:
            return False, "\n".join(errors)
        
        try:
            db.cursor.execute('''
                INSERT INTO patients (name, email, age, phone, patient_number, disease, doctor_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (self.name, self.email, self.age, self.phone, self.patient_number, self.disease, self.doctor_id))
            db.conn.commit()
            return True, "Patient added successfully!"
        except sqlite3.IntegrityError as e:
            if "email" in str(e):
                return False, "Email already exists."
            if "patient_number" in str(e):
                return False, "Patient number already exists."
            return False, "Database error occurred."
    
    def get_all(self, db):
        """Get all patients"""
        db.cursor.execute('SELECT * FROM patients')
        return db.cursor.fetchall()
    
    def search_by_disease(self, db, disease):
        """Search patients by disease"""
        db.cursor.execute('SELECT * FROM patients WHERE disease LIKE ?', (f'%{disease}%',))
        return db.cursor.fetchall()
    
    def get_by_id(self, db, patient_id):
        """Get patient by ID"""
        db.cursor.execute('SELECT * FROM patients WHERE id = ?', (patient_id,))
        return db.cursor.fetchone()
    
    def update(self, db, patient_id, name, email, age, phone, disease, doctor_id):
        """Update patient information"""
        temp_patient = Patient(patient_id, name, email, age, phone, "", disease, doctor_id)
        is_valid, errors = temp_patient.validate_all()
        if not is_valid:
            return False, "\n".join(errors)
        
        try:
            db.cursor.execute('''
                UPDATE patients SET name=?, email=?, age=?, phone=?, disease=?, doctor_id=?
                WHERE id=?
            ''', (name, email, age, phone, disease, doctor_id, patient_id))
            db.conn.commit()
            return True, "Patient updated successfully!"
        except sqlite3.IntegrityError as e:
            if "email" in str(e):
                return False, "Email already exists."
            return False, f"Error: {str(e)}"
    
    def delete(self, db, patient_id):
        """Delete patient"""
        db.cursor.execute('DELETE FROM patients WHERE id=?', (patient_id,))
        db.conn.commit()
        return True, "Patient deleted successfully!"


class ReportGenerator:
    """Generate PDF and Excel reports"""
    
    def export_doctors_to_pdf(self, db, filename="doctors_report.pdf"):
        """Export doctors to PDF"""
        c = canvas.Canvas(filename, pagesize=A4)
        width, height = A4
        
        c.setFont("Helvetica-Bold", 20)
        c.drawString(200, height - 50, "Doctors Report")
        c.setFont("Helvetica", 10)
        c.drawString(50, height - 80, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        
        y_position = height - 120
        doc_obj = Doctor(None, "", "", 0, "", "", "")
        doctors = doc_obj.get_all(db)
        
        for doc in doctors:
            if y_position < 100:
                c.showPage()
                y_position = height - 50
            
            patient_count = doc_obj.get_patient_count(db, doc[0])
            text = f"ID: {doc[0]} | Name: {doc[1]} | Specialty: {doc[6]} | Patients: {patient_count}"
            c.drawString(50, y_position, text)
            y_position -= 20
        
        c.save()
        return filename
    
    def export_patients_to_pdf(self, db, filename="patients_report.pdf"):
        """Export patients to PDF"""
        c = canvas.Canvas(filename, pagesize=A4)
        width, height = A4
        
        c.setFont("Helvetica-Bold", 20)
        c.drawString(200, height - 50, "Patients Report")
        c.setFont("Helvetica", 10)
        c.drawString(50, height - 80, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        
        y_position = height - 120
        pat_obj = Patient(None, "", "", 0, "", "", "")
        patients = pat_obj.get_all(db)
        
        for pat in patients:
            if y_position < 100:
                c.showPage()
                y_position = height - 50
            
            text = f"ID: {pat[0]} | Name: {pat[1]} | Disease: {pat[6]} | Doctor ID: {pat[7]}"
            c.drawString(50, y_position, text)
            y_position -= 20
        
        c.save()
        return filename
    
    def export_doctors_to_excel(self, db, filename="doctors_report.xlsx"):
        """Export doctors to Excel"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Doctors"
        
        headers = ['ID', 'Name', 'Email', 'Age', 'Phone', 'Doctor#', 'Specialty', 'Patient Count']
        ws.append(headers)
        
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
        
        doc_obj = Doctor(None, "", "", 0, "", "", "")
        doctors = doc_obj.get_all(db)
        for doc in doctors:
            patient_count = doc_obj.get_patient_count(db, doc[0])
            ws.append([doc[0], doc[1], doc[2], doc[3], doc[4], doc[5], doc[6], patient_count])
        
        wb.save(filename)
        return filename
    
    def export_patients_to_excel(self, db, filename="patients_report.xlsx"):
        """Export patients to Excel"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Patients"
        
        headers = ['ID', 'Name', 'Email', 'Age', 'Phone', 'Patient#', 'Disease', 'Doctor ID']
        ws.append(headers)
        
        header_fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
        
        pat_obj = Patient(None, "", "", 0, "", "", "")
        patients = pat_obj.get_all(db)
        for pat in patients:
            ws.append([pat[0], pat[1], pat[2], pat[3], pat[4], pat[5], pat[6], pat[7]])
        
        wb.save(filename)
        return filename


# ============== GUI Application ==============
class HospitalGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("🏥 Hospital Management System")
        self.root.geometry("1100x700")
        self.db = Database()
        
        # ================== Seed Database (Runs Once) ==================
        try:
            # Insert Doctors
            doctors_data = [
                ("Ahmad Salim", "ahmad.salim@example.com", 45, "0991122334", "D1001", "Cardiology", "pass123"),
                ("Rana Hassan", "rana.hassan@example.com", 38, "0995566778", "D1002", "Pediatrics", "pass123"),
                ("Samer Khalil", "samer.khalil@example.com", 50, "0999988776", "D1003", "Neurology", "pass123"),
            ]

            for name, email, age, phone, number, specialty, pwd in doctors_data:
                hashed = hashlib.sha256(pwd.encode()).hexdigest()
                self.db.cursor.execute("""
                    INSERT OR IGNORE INTO doctors(name, email, age, phone, doctor_number, specialty, password)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (name, email, age, phone, number, specialty, hashed))

            # Insert Patients
            patients_data = [
                ("Ali Mohammad", "ali.moh@example.com", 30, "0932211334", "P2001", "Heart Disease", 1),
                ("Sara Fadel", "sara.fadel@example.com", 12, "0935488122", "P2002", "Flu", 2),
                ("Nour Khaled", "nour.khaled@example.com", 25, "0953344556", "P2003", "Migraine", 3),
            ]

            for name, email, age, phone, pnum, disease, did in patients_data:
                self.db.cursor.execute("""
                    INSERT OR IGNORE INTO patients(name, email, age, phone, patient_number, disease, doctor_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (name, email, age, phone, pnum, disease, did))

            self.db.conn.commit()

        except Exception as e:
            print("SEED ERROR:", e)
        # ===============================================================

        self.doctor_obj = Doctor(None, "", "", 0, "", "", "")
        self.patient_obj = Patient(None, "", "", 0, "", "", "")
        self.report_obj = ReportGenerator()
        
        self.colors = {
            'primary': '#2E86AB',
            'secondary': '#A23B72',
            'success': '#06A77D',
            'danger': '#D84654',
            'warning': '#F18F01',
            'bg': '#F8F9FA',
            'dark': '#2C3E50',
            'light': '#ECF0F1',
            'white': '#FFFFFF'
        }
        
        self.root.configure(bg=self.colors['bg'])
        
        self.title_font = TkFont(family="Segoe UI", size=16, weight="bold")
        self.label_font = TkFont(family="Segoe UI", size=10)
        self.button_font = TkFont(family="Segoe UI", size=9, weight="bold")
        
        self.setup_styles()
        self.create_header()
        
        self.notebook = ttk.Notebook(root, style='Modern.TNotebook')
        self.notebook.pack(fill='both', expand=True, padx=20, pady=(10, 20))
        
        self.create_dashboard_tab()
        self.create_patient_tab()
        self.create_doctor_tab()
        self.create_reports_tab()
        self.create_login_tab()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        style.configure('Modern.TNotebook', background=self.colors['bg'], borderwidth=0)
        style.configure('Modern.TNotebook.Tab', 
                       background=self.colors['light'],
                       foreground=self.colors['dark'],
                       padding=[20, 10],
                       font=('Segoe UI', 10, 'bold'))
        style.map('Modern.TNotebook.Tab',
                 background=[('selected', self.colors['primary'])],
                 foreground=[('selected', self.colors['white'])])
        
        style.configure('Card.TFrame', background=self.colors['white'], relief='flat')
        style.configure('Modern.TLabelframe', background=self.colors['white'], 
                       foreground=self.colors['dark'], borderwidth=2)
        style.configure('Modern.TLabelframe.Label', background=self.colors['white'],
                       foreground=self.colors['primary'], font=('Segoe UI', 11, 'bold'))
        
        style.configure('Modern.Treeview', 
                       background=self.colors['white'],
                       foreground=self.colors['dark'],
                       fieldbackground=self.colors['white'],
                       borderwidth=0,
                       font=('Segoe UI', 9))
        style.configure('Modern.Treeview.Heading',
                       background=self.colors['primary'],
                       foreground=self.colors['white'],
                       borderwidth=0,
                       font=('Segoe UI', 10, 'bold'))
        style.map('Modern.Treeview', background=[('selected', self.colors['primary'])])
    
    def create_header(self):
        header = tk.Frame(self.root, bg=self.colors['primary'], height=80)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        title = tk.Label(header, text="🏥 Hospital Management System",
                        font=TkFont(family="Segoe UI", size=24, weight="bold"),
                        bg=self.colors['primary'], fg=self.colors['white'])
        title.pack(side='left', padx=30, pady=20)
        
        subtitle = tk.Label(header, text="Professional Healthcare Management",
                           font=TkFont(family="Segoe UI", size=10),
                           bg=self.colors['primary'], fg=self.colors['light'])
        subtitle.pack(side='left', padx=(0, 30))
    
    def create_modern_button(self, parent, text, command, color='primary', icon=''):
        btn = tk.Button(parent, text=f"{icon} {text}",
                       command=command,
                       bg=self.colors[color],
                       fg=self.colors['white'],
                       font=self.button_font,
                       relief='flat',
                       padx=20, pady=8,
                       cursor='hand2',
                       activebackground=self.colors['dark'],
                       activeforeground=self.colors['white'])
        
        def on_enter(e):
            btn['background'] = self.colors['dark']
        def on_leave(e):
            btn['background'] = self.colors[color]
        
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        
        return btn
    
    def create_modern_entry(self, parent):
        entry = ttk.Entry(parent, font=self.label_font, width=28)
        return entry
    
    def load_doctors_to_combo(self):
        """Load all doctors into the combobox"""
        doctors = self.doctor_obj.get_all(self.db)
        doctor_list = []
        self.doctor_dict = {}
        
        for doc in doctors:
            display_text = f"Dr. {doc[1]} - {doc[6]} (ID: {doc[0]})"
            doctor_list.append(display_text)
            self.doctor_dict[display_text] = doc[0]
        
        self.pat_doctor_combo['values'] = doctor_list
        if doctor_list:
            self.pat_doctor_combo.current(0)
    
    def create_dashboard_tab(self):
        dash_frame = ttk.Frame(self.notebook, style='Card.TFrame')
        self.notebook.add(dash_frame, text="📊 Dashboard")
        
        stats_container = tk.Frame(dash_frame, bg=self.colors['bg'])
        stats_container.pack(fill='both', expand=True, padx=30, pady=30)
        
        title = tk.Label(stats_container, text="System Overview",
                        font=TkFont(family="Segoe UI", size=18, weight="bold"),
                        bg=self.colors['bg'], fg=self.colors['dark'])
        title.pack(pady=(0, 30))
        
        cards_frame = tk.Frame(stats_container, bg=self.colors['bg'])
        cards_frame.pack()
        
        doctors = self.doctor_obj.get_all(self.db)
        patients = self.patient_obj.get_all(self.db)
        
        self.create_stat_card(cards_frame, "👨‍⚕️", "Total Doctors", 
                             len(doctors), self.colors['primary'], 0, 0)
        
        self.create_stat_card(cards_frame, "🏥", "Total Patients", 
                             len(patients), self.colors['success'], 0, 1)
        
        actions_frame = tk.Frame(stats_container, bg=self.colors['bg'])
        actions_frame.pack(pady=40)
        
        tk.Label(actions_frame, text="Quick Actions",
                font=TkFont(family="Segoe UI", size=14, weight="bold"),
                bg=self.colors['bg'], fg=self.colors['dark']).pack(pady=(0, 20))
        
        btn_frame = tk.Frame(actions_frame, bg=self.colors['bg'])
        btn_frame.pack()
        
        self.create_modern_button(btn_frame, "Add Doctor", 
                                lambda: self.notebook.select(self.doctor_tab), 'primary', '➕').pack(side='left', padx=10)

        self.create_modern_button(btn_frame, "Add Patient", 
                                lambda: self.notebook.select(self.patient_tab), 'success', '➕').pack(side='left', padx=10)

        self.create_modern_button(btn_frame, "Generate Report", 
                                lambda: self.notebook.select(self.reports_tab), 'warning', '📄').pack(side='left', padx=10)

        self.create_modern_button(btn_frame, "Refresh", 
                                self.refresh_dashboard, 'secondary', '🔄').pack(side='left', padx=10)

    
    def create_stat_card(self, parent, icon, title, value, color, row, col):
        card = tk.Frame(parent, bg=color, width=220, height=220)
        card.grid(row=row, column=col, padx=15, pady=15)
        card.grid_propagate(False)
        
        content = tk.Frame(card, bg=color)
        content.place(relx=0.5, rely=0.5, anchor='center')
        
        tk.Label(content, text=icon, font=TkFont(size=40), 
                bg=color, fg=self.colors['white']).pack()
        tk.Label(content, text=str(value), 
                font=TkFont(family="Segoe UI", size=32, weight="bold"),
                bg=color, fg=self.colors['white']).pack()
        tk.Label(content, text=title, 
                font=TkFont(family="Segoe UI", size=11),
                bg=color, fg=self.colors['white']).pack()
    
    def refresh_dashboard(self):
        self.notebook.forget(0)
        self.create_dashboard_tab()
        self.notebook.select(0)
    
    def create_doctor_tab(self):
        self.doctor_tab = tk.Frame(self.notebook, bg=self.colors['white'])
        self.notebook.add(self.doctor_tab, text="👨‍⚕️ Doctors")
        doctor_frame = self.doctor_tab

        
        container = tk.Frame(doctor_frame, bg=self.colors['white'])
        container.pack(fill='both', expand=True, padx=20, pady=20)
        
        input_frame = ttk.LabelFrame(container, text="  Doctor Information  ", 
                                     style='Modern.TLabelframe', padding=20)
        input_frame.pack(fill='x', pady=(0, 15))
        
        row1 = tk.Frame(input_frame, bg=self.colors['white'])
        row1.pack(fill='x', pady=5)
        
        tk.Label(row1, text="Name:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.doc_name = self.create_modern_entry(row1)
        self.doc_name.pack(side='left', padx=(0, 20))
        
        tk.Label(row1, text="Email:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.doc_email = self.create_modern_entry(row1)
        self.doc_email.pack(side='left')
        
        row2 = tk.Frame(input_frame, bg=self.colors['white'])
        row2.pack(fill='x', pady=5)
        
        tk.Label(row2, text="Age:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.doc_age = self.create_modern_entry(row2)
        self.doc_age.pack(side='left', padx=(0, 20))
        
        tk.Label(row2, text="Phone:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.doc_phone = self.create_modern_entry(row2)
        self.doc_phone.pack(side='left')
        
        row3 = tk.Frame(input_frame, bg=self.colors['white'])
        row3.pack(fill='x', pady=5)
        
        tk.Label(row3, text="Specialty:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        
        specialties = ['Cardiology', 'Dermatology', 'Emergency Medicine', 'Endocrinology', 
                       'Family Medicine', 'Gastroenterology', 'General Surgery', 'Internal Medicine',
                       'Neurology', 'Obstetrics and Gynecology', 'Oncology', 'Ophthalmology',
                       'Orthopedics', 'Pediatrics', 'Psychiatry', 'Radiology', 'Urology']
        
        self.doc_specialty = ttk.Combobox(row3, font=self.label_font, width=26, 
                                          values=specialties, state='readonly')
        self.doc_specialty.pack(side='left')
        
        row4 = tk.Frame(input_frame, bg=self.colors['white'])
        row4.pack(fill='x', pady=5)
        
        tk.Label(row4, text="Password:", font=self.label_font, 
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.doc_password = ttk.Entry(row4, font=self.label_font, width=28, show="●")
        self.doc_password.pack(side='left')
        
        btn_frame = tk.Frame(container, bg=self.colors['white'])
        btn_frame.pack(fill='x', pady=10)
        
        self.create_modern_button(btn_frame, "Add Doctor", self.add_doctor, 'success', '➕').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Update", self.update_doctor, 'primary', '✏️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Delete", self.delete_doctor, 'danger', '🗑️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Clear", self.clear_doctor_fields, 'secondary', '✖️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Refresh", self.refresh_doctors, 'primary', '🔄').pack(side='left', padx=5)
        
        search_frame = tk.Frame(container, bg=self.colors['white'])
        search_frame.pack(fill='x', pady=10)
        
        tk.Label(search_frame, text="🔍 Search by Specialty:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark']).pack(side='left', padx=5)
        self.doc_search = self.create_modern_entry(search_frame)
        self.doc_search.pack(side='left', padx=5)
        self.create_modern_button(search_frame, "Search", self.search_doctors, 'primary', '🔎').pack(side='left', padx=5)
        
        tree_container = tk.Frame(container, bg=self.colors['white'])
        tree_container.pack(fill='both', expand=True, pady=10)
        
        self.doctor_tree = ttk.Treeview(tree_container, 
                                       columns=('Doctor#', 'Name', 'Email', 'Specialty', 'Patients'),
                                       show='headings', style='Modern.Treeview', height=12)
        
        self.doctor_tree.heading('Doctor#', text='Doctor #')
        self.doctor_tree.heading('Name', text='Name')
        self.doctor_tree.heading('Email', text='Email')
        self.doctor_tree.heading('Specialty', text='Specialty')
        self.doctor_tree.heading('Patients', text='👥 Patients')
        
        self.doctor_tree.column('Doctor#', width=80, anchor='center')
        self.doctor_tree.column('Name', width=180)
        self.doctor_tree.column('Email', width=220)
        self.doctor_tree.column('Specialty', width=150)
        self.doctor_tree.column('Patients', width=100, anchor='center')
        
        scrollbar = ttk.Scrollbar(tree_container, orient='vertical', command=self.doctor_tree.yview)
        self.doctor_tree.configure(yscrollcommand=scrollbar.set)
        
        self.doctor_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        self.doctor_tree.bind('<ButtonRelease-1>', self.on_doctor_select)
        self.refresh_doctors()
    
    def create_patient_tab(self):
        self.patient_tab = tk.Frame(self.notebook, bg=self.colors['white'])
        self.notebook.add(self.patient_tab, text="🏥 Patients")
        patient_frame = self.patient_tab

        
        container = tk.Frame(patient_frame, bg=self.colors['white'])
        container.pack(fill='both', expand=True, padx=20, pady=20)
        
        input_frame = ttk.LabelFrame(container, text="  Patient Information  ",
                                     style='Modern.TLabelframe', padding=20)
        input_frame.pack(fill='x', pady=(0, 15))
        
        row1 = tk.Frame(input_frame, bg=self.colors['white'])
        row1.pack(fill='x', pady=5)
        
        tk.Label(row1, text="Name:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.pat_name = self.create_modern_entry(row1)
        self.pat_name.pack(side='left', padx=(0, 20))
        
        tk.Label(row1, text="Email:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.pat_email = self.create_modern_entry(row1)
        self.pat_email.pack(side='left')
        
        row2 = tk.Frame(input_frame, bg=self.colors['white'])
        row2.pack(fill='x', pady=5)
        
        tk.Label(row2, text="Age:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.pat_age = self.create_modern_entry(row2)
        self.pat_age.pack(side='left', padx=(0, 20))
        
        tk.Label(row2, text="Phone:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.pat_phone = self.create_modern_entry(row2)
        self.pat_phone.pack(side='left')
        
        row3 = tk.Frame(input_frame, bg=self.colors['white'])
        row3.pack(fill='x', pady=5)
        
        tk.Label(row3, text="Disease:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        self.pat_disease = self.create_modern_entry(row3)
        self.pat_disease.pack(side='left')
        
        row4 = tk.Frame(input_frame, bg=self.colors['white'])
        row4.pack(fill='x', pady=5)
        
        tk.Label(row4, text="Select Doctor:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark'], width=12, anchor='w').pack(side='left')
        
        self.pat_doctor_combo = ttk.Combobox(row4, font=self.label_font, width=26, state='readonly')
        self.pat_doctor_combo.pack(side='left')
        self.load_doctors_to_combo()
        
        btn_frame = tk.Frame(container, bg=self.colors['white'])
        btn_frame.pack(fill='x', pady=10)
        
        self.create_modern_button(btn_frame, "Add Patient", self.add_patient, 'success', '➕').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Update", self.update_patient, 'primary', '✏️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Delete", self.delete_patient, 'danger', '🗑️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Clear", self.clear_patient_fields, 'secondary', '✖️').pack(side='left', padx=5)
        self.create_modern_button(btn_frame, "Refresh", self.refresh_patients, 'primary', '🔄').pack(side='left', padx=5)
        
        search_frame = tk.Frame(container, bg=self.colors['white'])
        search_frame.pack(fill='x', pady=10)
        
        tk.Label(search_frame, text="🔍 Search by Disease:", font=self.label_font,
                bg=self.colors['white'], fg=self.colors['dark']).pack(side='left', padx=5)
        self.pat_search = self.create_modern_entry(search_frame)
        self.pat_search.pack(side='left', padx=5)
        self.create_modern_button(search_frame, "Search", self.search_patients, 'primary', '🔎').pack(side='left', padx=5)
        
        tree_container = tk.Frame(container, bg=self.colors['white'])
        tree_container.pack(fill='both', expand=True, pady=10)
        
        self.patient_tree = ttk.Treeview(tree_container,
                                        columns=('Patient#', 'Name', 'Email', 'Disease', 'Doctor'),
                                        show='headings', style='Modern.Treeview', height=12)
        
        self.patient_tree.heading('Patient#', text='Patient #')
        self.patient_tree.heading('Name', text='Name')
        self.patient_tree.heading('Email', text='Email')
        self.patient_tree.heading('Disease', text='Disease')
        self.patient_tree.heading('Doctor', text='👨‍⚕️ Doctor')
        
        self.patient_tree.column('Patient#', width=80, anchor='center')
        self.patient_tree.column('Name', width=180)
        self.patient_tree.column('Email', width=220)
        self.patient_tree.column('Disease', width=150)
        self.patient_tree.column('Doctor', width=150, anchor='center')
        
        scrollbar = ttk.Scrollbar(tree_container, orient='vertical', command=self.patient_tree.yview)
        self.patient_tree.configure(yscrollcommand=scrollbar.set)
        
        self.patient_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        self.patient_tree.bind('<ButtonRelease-1>', self.on_patient_select)
        self.refresh_patients()
    
    def create_reports_tab(self):
        self.reports_tab = tk.Frame(self.notebook, bg=self.colors['white'])
        self.notebook.add(self.reports_tab, text="📄 Reports")
        reports_frame = self.reports_tab

        
        container = tk.Frame(reports_frame, bg=self.colors['white'])
        container.pack(fill='both', expand=True, padx=50, pady=50)
        
        title = tk.Label(container, text="📊 Generate Reports",
                        font=TkFont(family="Segoe UI", size=20, weight="bold"),
                        bg=self.colors['white'], fg=self.colors['dark'])
        title.pack(pady=(0, 20))
        
        pdf_card = tk.Frame(container, bg=self.colors['light'], relief='flat', bd=2)
        pdf_card.pack(fill='x', pady=15)
        
        pdf_header = tk.Frame(pdf_card, bg=self.colors['primary'], height=50)
        pdf_header.pack(fill='x')
        pdf_header.pack_propagate(False)
        
        tk.Label(pdf_header, text="📄 PDF Reports",
                font=TkFont(family="Segoe UI", size=14, weight="bold"),
                bg=self.colors['primary'], fg=self.colors['white']).pack(pady=12)
        
        pdf_content = tk.Frame(pdf_card, bg=self.colors['white'])
        pdf_content.pack(fill='x', padx=30, pady=20)
        
        self.create_modern_button(pdf_content, "Export Doctors to PDF",
                                 self.export_doctors_pdf, 'primary', '📄').pack(pady=8, fill='x')
        self.create_modern_button(pdf_content, "Export Patients to PDF",
                                 self.export_patients_pdf, 'success', '📄').pack(pady=8, fill='x')
        
        excel_card = tk.Frame(container, bg=self.colors['light'], relief='flat', bd=2)
        excel_card.pack(fill='x', pady=15)
        
        excel_header = tk.Frame(excel_card, bg=self.colors['success'], height=50)
        excel_header.pack(fill='x')
        excel_header.pack_propagate(False)
        
        tk.Label(excel_header, text="📊 Excel Reports",
                font=TkFont(family="Segoe UI", size=14, weight="bold"),
                bg=self.colors['success'], fg=self.colors['white']).pack(pady=12)
        
        excel_content = tk.Frame(excel_card, bg=self.colors['white'])
        excel_content.pack(fill='x', padx=30, pady=20)
        
        self.create_modern_button(excel_content, "Export Doctors to Excel",
                                 self.export_doctors_excel, 'primary', '📊').pack(pady=8, fill='x')
        self.create_modern_button(excel_content, "Export Patients to Excel",
                                 self.export_patients_excel, 'success', '📊').pack(pady=8, fill='x')
    
    def create_login_tab(self):
        login_frame = tk.Frame(self.notebook, bg=self.colors['white'])
        self.notebook.add(login_frame, text="🔐 Login")
        
        center_container = tk.Frame(login_frame, bg=self.colors['white'])
        center_container.place(relx=0.5, rely=0.5, anchor='center')
        
        login_card = tk.Frame(center_container, bg=self.colors['light'], width=450, height=400)
        login_card.pack()
        login_card.pack_propagate(False)
        
        header = tk.Frame(login_card, bg=self.colors['primary'], height=80)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="🔐 Doctor Login",
                font=TkFont(family="Segoe UI", size=20, weight="bold"),
                bg=self.colors['primary'], fg=self.colors['white']).pack(expand=True)
        
        form = tk.Frame(login_card, bg=self.colors['white'])
        form.pack(fill='both', expand=True, padx=40, pady=40)
        
        tk.Label(form, text="Doctor Number:",
                font=TkFont(family="Segoe UI", size=11),
                bg=self.colors['white'], fg=self.colors['dark']).pack(anchor='w', pady=(0, 5))
        self.login_number = ttk.Entry(form, font=self.label_font, width=35)
        self.login_number.pack(pady=(0, 20), ipady=8)
        
        tk.Label(form, text="Password:",
                font=TkFont(family="Segoe UI", size=11),
                bg=self.colors['white'], fg=self.colors['dark']).pack(anchor='w', pady=(0, 5))
        self.login_password = ttk.Entry(form, font=self.label_font, width=35, show="●")
        self.login_password.pack(pady=(0, 30), ipady=8)
        
        self.create_modern_button(form, "Login", self.doctor_login, 'primary', '🔓').pack(fill='x', ipady=5)
        
        self.login_result = tk.Label(form, text="",
                                     font=TkFont(family="Segoe UI", size=10),
                                     bg=self.colors['white'])
        self.login_result.pack(pady=15)
    
    def add_doctor(self):
        doctor = Doctor(None, self.doc_name.get(), self.doc_email.get(),
                       int(self.doc_age.get()) if self.doc_age.get() else 0, 
                       self.doc_phone.get(), self.db.get_next_doctor_number(), 
                       self.doc_specialty.get(), self.doc_password.get())
        
        if not doctor.validate_name():
            messagebox.showerror("Error", "Invalid name! Use only letters and spaces.")
            return
        if not doctor.validate_email():
            messagebox.showerror("Error", "Invalid email format!")
            return
        if not doctor.validate_phone():
            messagebox.showerror("Error", "Invalid phone format!")
            return
        
        success, msg = doctor.add_to_db(self.db)
        
        if success:
            messagebox.showinfo("Success", msg)
            self.clear_doctor_fields()
            self.refresh_doctors()
        else:
            messagebox.showerror("Error", msg)
    
    def update_doctor(self):
        selected = self.doctor_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a doctor to update!")
            return
        
        # Extract doctor ID from tags
        tags = self.doctor_tree.item(selected[0])['tags']
        doctor_id = None
        for tag in tags:
            if tag.startswith('id_'):
                doctor_id = int(tag.split('_')[1])
                break
        
        if not doctor_id:
            messagebox.showerror("Error", "Could not identify doctor!")
            return
        
        success, msg = self.doctor_obj.update(
            self.db, doctor_id, self.doc_name.get(), self.doc_email.get(),
            int(self.doc_age.get()), self.doc_phone.get(), self.doc_specialty.get()
        )
        
        if success:
            messagebox.showinfo("Success", msg)
            self.refresh_doctors()
        else:
            messagebox.showerror("Error", msg)
    
    def delete_doctor(self):
        selected = self.doctor_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a doctor to delete.")
            return

        item = self.doctor_tree.item(selected[0])
        tags = item.get("tags", [])

        doctor_id = None
        for tag in tags:
            if tag.startswith("id_"):
                doctor_id = int(tag.split("_")[1])
                break

        if doctor_id is None:
            messagebox.showerror("Error", "Doctor ID not found.")
            return

        patient_count = self.doctor_obj.get_patient_count(self.db, doctor_id)

        if patient_count > 0:
            confirm = messagebox.askyesno(
                "Warning",
                f"This doctor has {patient_count} patient(s).\n\n"
                "Deleting will unassign all patients.\n\n"
                "Continue?"
            )
            if not confirm:
                return
        else:
            if not messagebox.askyesno(
                "Confirm",
                "Are you sure you want to delete this doctor?"
            ):
                return

        success, msg = self.doctor_obj.delete(self.db, doctor_id)

        if success:
            messagebox.showinfo("Success", msg)
            self.refresh_doctors()
            self.refresh_patients()
            self.refresh_dashboard()
        else:
            messagebox.showerror("Error", msg)


    
    def refresh_doctors(self):
        for item in self.doctor_tree.get_children():
            self.doctor_tree.delete(item)
        
        doctors = self.doctor_obj.get_all(self.db)
        for i, doc in enumerate(doctors):
            patient_count = self.doctor_obj.get_patient_count(self.db, doc[0])
            tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            # Display: Doctor#, Name, Email, Specialty, Patient Count
            # But store doctor ID in a hidden way using item's tags
            item_id = self.doctor_tree.insert('', 'end', 
                                             values=(doc[5], doc[1], doc[2], doc[6], patient_count), 
                                             tags=(tag, f'id_{doc[0]}'))
        
        self.doctor_tree.tag_configure('evenrow', background='#F8F9FA')
        self.doctor_tree.tag_configure('oddrow', background='#FFFFFF')
        
        self.load_doctors_to_combo()
    
    def search_doctors(self):
        for item in self.doctor_tree.get_children():
            self.doctor_tree.delete(item)
        
        doctors = self.doctor_obj.search_by_specialty(self.db, self.doc_search.get())
        for i, doc in enumerate(doctors):
            patient_count = self.doctor_obj.get_patient_count(self.db, doc[0])
            tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            self.doctor_tree.insert('', 'end', 
                                   values=(doc[5], doc[1], doc[2], doc[6], patient_count), 
                                   tags=(tag, f'id_{doc[0]}'))
        
        self.doctor_tree.tag_configure('evenrow', background='#F8F9FA')
        self.doctor_tree.tag_configure('oddrow', background='#FFFFFF')
    
    def on_doctor_select(self, event):
        selected = self.doctor_tree.selection()
        if selected:
            # Extract doctor ID from tags
            tags = self.doctor_tree.item(selected[0])['tags']
            doctor_id = None
            for tag in tags:
                if tag.startswith('id_'):
                    doctor_id = int(tag.split('_')[1])
                    break
            
            if doctor_id:
                doctor = self.doctor_obj.get_by_id(self.db, doctor_id)
                if doctor:
                    self.doc_name.delete(0, 'end')
                    self.doc_name.insert(0, doctor[1])
                    self.doc_email.delete(0, 'end')
                    self.doc_email.insert(0, doctor[2])
                    self.doc_age.delete(0, 'end')
                    self.doc_age.insert(0, doctor[3])
                    self.doc_phone.delete(0, 'end')
                    self.doc_phone.insert(0, doctor[4])
                    # Doctor number is auto-generated, no need to fill
                    self.doc_specialty.set(doctor[6])  # Use .set() for Combobox
    
    def clear_doctor_fields(self):
        self.doc_name.delete(0, 'end')
        self.doc_email.delete(0, 'end')
        self.doc_age.delete(0, 'end')
        self.doc_phone.delete(0, 'end')
        # Don't clear doc_number - it's auto-generated
        self.doc_specialty.set('')  # Use .set() for Combobox
        self.doc_password.delete(0, 'end')
    
    def add_patient(self):
        selected_doctor = self.pat_doctor_combo.get()
        doctor_id = self.doctor_dict.get(selected_doctor) if selected_doctor else None
        
        patient = Patient(None, self.pat_name.get(), self.pat_email.get(),
                         int(self.pat_age.get()) if self.pat_age.get() else 0,
                         self.pat_phone.get(), self.db.get_next_patient_number(),
                         self.pat_disease.get(), doctor_id)
        
        if not patient.validate_name():
            messagebox.showerror("Error", "Invalid name!")
            return
        if not patient.validate_email():
            messagebox.showerror("Error", "Invalid email format!")
            return
        if not patient.validate_phone():
            messagebox.showerror("Error", "Invalid phone format!")
            return
        
        success, msg = patient.add_to_db(self.db)
        
        if success:
            messagebox.showinfo("Success", msg)
            self.clear_patient_fields()
            self.refresh_patients()
        else:
            messagebox.showerror("Error", msg)
    
    def update_patient(self):
        selected = self.patient_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a patient to update!")
            return
        
        # Extract patient ID from tags
        tags = self.patient_tree.item(selected[0])['tags']
        patient_id = None
        for tag in tags:
            if tag.startswith('id_'):
                patient_id = int(tag.split('_')[1])
                break
        
        if not patient_id:
            messagebox.showerror("Error", "Could not identify patient!")
            return
        
        selected_doctor = self.pat_doctor_combo.get()
        doctor_id = self.doctor_dict.get(selected_doctor) if selected_doctor else None
        
        success, msg = self.patient_obj.update(
            self.db, patient_id, self.pat_name.get(), self.pat_email.get(),
            int(self.pat_age.get()), self.pat_phone.get(), self.pat_disease.get(), doctor_id
        )
        
        if success:
            messagebox.showinfo("Success", msg)
            self.refresh_patients()
        else:
            messagebox.showerror("Error", msg)
    
    def delete_patient(self):
        selected = self.patient_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a patient to delete!")
            return
        
        if messagebox.askyesno("Confirm", "Are you sure you want to delete this patient?"):
            # Extract patient ID from tags
            tags = self.patient_tree.item(selected[0])['tags']
            patient_id = None
            for tag in tags:
                if tag.startswith('id_'):
                    patient_id = int(tag.split('_')[1])
                    break
            
            if patient_id:
                success, msg = self.patient_obj.delete(self.db, patient_id)
                messagebox.showinfo("Success", msg)
                self.clear_patient_fields()
                self.refresh_patients()
    
    def refresh_patients(self):
        for item in self.patient_tree.get_children():
            self.patient_tree.delete(item)
        
        patients = self.patient_obj.get_all(self.db)
        for i, pat in enumerate(patients):
            # Get doctor number instead of ID
            doctor_display = ""
            if pat[7]:  # if doctor_id exists
                doctor = self.doctor_obj.get_by_id(self.db, pat[7])
                if doctor:
                    doctor_display = f"{doctor[5]} - Dr. {doctor[1]}"
            
            tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            # Display: Patient#, Name, Email, Disease, Doctor Info
            self.patient_tree.insert('', 'end', 
                                    values=(pat[5], pat[1], pat[2], pat[6], doctor_display), 
                                    tags=(tag, f'id_{pat[0]}'))
        
        self.patient_tree.tag_configure('evenrow', background='#F8F9FA')
        self.patient_tree.tag_configure('oddrow', background='#FFFFFF')
    
    def search_patients(self):
        for item in self.patient_tree.get_children():
            self.patient_tree.delete(item)
        
        patients = self.patient_obj.search_by_disease(self.db, self.pat_search.get())
        for i, pat in enumerate(patients):
            # Get doctor number instead of ID
            doctor_display = ""
            if pat[7]:  # if doctor_id exists
                doctor = self.doctor_obj.get_by_id(self.db, pat[7])
                if doctor:
                    doctor_display = f"{doctor[5]} - Dr. {doctor[1]}"
            
            tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            self.patient_tree.insert('', 'end', 
                                    values=(pat[5], pat[1], pat[2], pat[6], doctor_display), 
                                    tags=(tag, f'id_{pat[0]}'))
        
        self.patient_tree.tag_configure('evenrow', background='#F8F9FA')
        self.patient_tree.tag_configure('oddrow', background='#FFFFFF')
    
    def on_patient_select(self, event):
        selected = self.patient_tree.selection()
        if selected:
            # Extract patient ID from tags
            tags = self.patient_tree.item(selected[0])['tags']
            patient_id = None
            for tag in tags:
                if tag.startswith('id_'):
                    patient_id = int(tag.split('_')[1])
                    break
            
            if patient_id:
                patient = self.patient_obj.get_by_id(self.db, patient_id)
                if patient:
                    self.pat_name.delete(0, 'end')
                    self.pat_name.insert(0, patient[1])
                    self.pat_email.delete(0, 'end')
                    self.pat_email.insert(0, patient[2])
                    self.pat_age.delete(0, 'end')
                    self.pat_age.insert(0, patient[3])
                    self.pat_phone.delete(0, 'end')
                    self.pat_phone.insert(0, patient[4])
                    # Patient number is auto-generated, no need to fill
                    self.pat_disease.delete(0, 'end')
                    self.pat_disease.insert(0, patient[6])
                    
                    if patient[7]:
                        for display_text, doc_id in self.doctor_dict.items():
                            if doc_id == patient[7]:
                                self.pat_doctor_combo.set(display_text)
                                break
                    else:
                        self.pat_doctor_combo.set('')
    
    def clear_patient_fields(self):
        self.pat_name.delete(0, 'end')
        self.pat_email.delete(0, 'end')
        self.pat_age.delete(0, 'end')
        self.pat_phone.delete(0, 'end')
        # Don't clear pat_number - it's auto-generated
        self.pat_disease.delete(0, 'end')
        self.pat_doctor_combo.set('')
        self.load_doctors_to_combo()
    
    def export_doctors_pdf(self):
        filename = filedialog.asksaveasfilename(defaultextension=".pdf",
                                                filetypes=[("PDF files", "*.pdf")])
        if filename:
            self.report_obj.export_doctors_to_pdf(self.db, filename)
            messagebox.showinfo("Success", f"Report saved!\n{filename}")
    
    def export_patients_pdf(self):
        filename = filedialog.asksaveasfilename(defaultextension=".pdf",
                                                filetypes=[("PDF files", "*.pdf")])
        if filename:
            self.report_obj.export_patients_to_pdf(self.db, filename)
            messagebox.showinfo("Success", f"Report saved!\n{filename}")
    
    def export_doctors_excel(self):
        filename = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                                filetypes=[("Excel files", "*.xlsx")])
        if filename:
            self.report_obj.export_doctors_to_excel(self.db, filename)
            messagebox.showinfo("Success", f"Report saved!\n{filename}")
    
    def export_patients_excel(self):
        filename = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                                filetypes=[("Excel files", "*.xlsx")])
        if filename:
            self.report_obj.export_patients_to_excel(self.db, filename)
            messagebox.showinfo("Success", f"Report saved!\n{filename}")
    
    def doctor_login(self):
        doctor = self.doctor_obj.login(self.db, self.login_number.get(), self.login_password.get())
        if doctor:
            self.login_result.config(text=f"✅ Login successful! Welcome Dr. {doctor[1]}",
                                    foreground=self.colors['success'])
            messagebox.showinfo("Success", f"Welcome Dr. {doctor[1]}!\n\nSpecialty: {doctor[6]}")
        else:
            self.login_result.config(text="❌ Invalid credentials!",
                                    foreground=self.colors['danger'])
            messagebox.showerror("Error", "Invalid doctor number or password!")
    
    def __del__(self):
        self.db.close()


if __name__ == "__main__":
    root = tk.Tk()
    app = HospitalGUI(root)
    root.mainloop()