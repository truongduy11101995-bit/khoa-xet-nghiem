import sqlite3
import os
import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import (
    DATABASE_URL, DB_PATH, init_directories, BIEU_MAU_PHIEU_KQ,
    BIEU_MAU_2429, BIEU_MAU_HANH_CHINH, HO_SO_DIR, MAX_ACTIVE_STAFF
)
from backend.auth import hash_password
from backend.db_adapter import connect_postgres

def is_cloud_db() -> bool:
    """Return True if using Cloud PostgreSQL (Supabase) via DATABASE_URL."""
    return bool(DATABASE_URL and DATABASE_URL.strip().startswith(("postgres://", "postgresql://")))

def get_db():
    """
    Returns active database connection:
    - If DATABASE_URL is configured: connects to Supabase (PostgreSQL) via adapter.
    - Otherwise: connects to local SQLite file with WAL mode and Vietnamese lowercase support.
    """
    if is_cloud_db():
        return connect_postgres(DATABASE_URL)

    # Local SQLite
    init_directories()
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.create_function("VN_LOWER", 1, lambda s: s.lower() if s else "")
    return conn

def init_db():
    """Initialize schema and seed initial data if needed."""
    if is_cloud_db():
        _init_postgres_db()
    else:
        _init_sqlite_db()

def _init_postgres_db():
    """Initialize schema on PostgreSQL / Supabase."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username VARCHAR(100) UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name VARCHAR(255) NOT NULL,
        title VARCHAR(255) NOT NULL,
        role VARCHAR(50) NOT NULL CHECK(role IN ('truong_khoa', 'ktv_truong', 'ktv')),
        folder_name VARCHAR(255) NOT NULL,
        dob VARCHAR(50),
        phone VARCHAR(50),
        email VARCHAR(255),
        cchn VARCHAR(100),
        cchn_date VARCHAR(50),
        cchn_scope TEXT,
        education TEXT,
        specialty TEXT,
        status VARCHAR(20) DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS positions (
        id SERIAL PRIMARY KEY,
        code VARCHAR(50) UNIQUE NOT NULL,
        name VARCHAR(255) NOT NULL,
        category VARCHAR(50) NOT NULL CHECK(category IN ('blood', 'machine', 'warehouse', 'quality_2429', 'direct')),
        description TEXT,
        sort_order INTEGER DEFAULT 0
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schedules (
        id SERIAL PRIMARY KEY,
        work_date VARCHAR(50) NOT NULL,
        shift VARCHAR(20) NOT NULL CHECK(shift IN ('sang', 'chieu', 'truc')),
        position_id INTEGER NOT NULL REFERENCES positions(id) ON DELETE CASCADE,
        user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        note TEXT,
        created_by INTEGER REFERENCES users(id),
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT unique_schedule_slot UNIQUE(work_date, shift, position_id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leave_requests (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        leave_date VARCHAR(50) NOT NULL,
        leave_type VARCHAR(50) NOT NULL CHECK(leave_type IN ('phep_nam', 'nghi_bu', 'di_hoc', 'viec_rieng')),
        shift VARCHAR(20) DEFAULT 'all' CHECK(shift IN ('all', 'sang', 'chieu')),
        reason TEXT NOT NULL,
        status VARCHAR(20) DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected')),
        reviewed_by INTEGER REFERENCES users(id),
        review_note TEXT,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id SERIAL PRIMARY KEY,
        category VARCHAR(50) NOT NULL CHECK(category IN ('phieu_kq_hen', 'so_sach_2429', 'bia_hanh_chinh')),
        code VARCHAR(100),
        title VARCHAR(255) NOT NULL,
        file_name VARCHAR(255) NOT NULL,
        file_ext VARCHAR(50) NOT NULL,
        file_path TEXT NOT NULL,
        file_size BIGINT DEFAULT 0,
        version VARCHAR(50) DEFAULT '1.0',
        description TEXT,
        uploaded_by INTEGER REFERENCES users(id),
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS employee_files (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        doc_type VARCHAR(50) NOT NULL CHECK(doc_type IN ('bang_cap', 'cchn', 'atsh', 'gksk', 'syll', 'mo_ta_cv', 'khac')),
        title VARCHAR(255) NOT NULL,
        file_name VARCHAR(255) NOT NULL,
        file_path TEXT NOT NULL,
        file_size BIGINT DEFAULT 0,
        uploaded_by INTEGER REFERENCES users(id),
        uploaded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_logs (
        id SERIAL PRIMARY KEY,
        user_id INTEGER,
        action VARCHAR(100) NOT NULL,
        details TEXT,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS allowed_ips (
        id SERIAL PRIMARY KEY,
        ip_address VARCHAR(100) UNIQUE NOT NULL,
        description VARCHAR(255),
        added_by VARCHAR(100),
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS qaqc_store (
        id SERIAL PRIMARY KEY,
        store_key VARCHAR(100) UNIQUE NOT NULL,
        data_json TEXT NOT NULL,
        version VARCHAR(100) NOT NULL,
        updated_by VARCHAR(255),
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS shift_handovers (
        id SERIAL PRIMARY KEY,
        handover_date VARCHAR(20) NOT NULL,
        shift_time VARCHAR(50) NOT NULL,
        outgoing_user_id INTEGER,
        outgoing_name VARCHAR(255) NOT NULL,
        incoming_user_id INTEGER,
        incoming_name VARCHAR(255) NOT NULL,
        equipment_status TEXT,
        pending_samples TEXT,
        notes TEXT,
        created_by INTEGER,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leave_adjustments (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        year INTEGER NOT NULL,
        delta REAL NOT NULL,
        reason TEXT DEFAULT '',
        adjusted_by INTEGER REFERENCES users(id),
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()

    _seed_users(cursor)
    _seed_positions(cursor)
    _seed_sample_schedules(cursor)
    _sync_real_inventory_20261125(cursor)
    _sync_staff_list_20261127(cursor)
    _sync_schedule_template_20261127(cursor)
    _sync_schedule_template_20261203(cursor)
    _sync_lm2_20261207(cursor)
    _sync_attendance_rules_20261207(cursor)
    _sync_schedule_20261207_final(cursor)
    _sync_schedule_20261207_3weeks(cursor)
    _sync_schedule_20261208_v2(cursor)
    _sync_schedule_20261209_v3(cursor)
    _sync_schedule_20261209_v4(cursor)
    _sync_schedule_20261210_w2(cursor)
    _seed_employee_files_from_disk(cursor)
    _sync_schedule_template_20261203(cursor)

    conn.commit()
    conn.close()

def _init_sqlite_db():
    """Initialize schema on local SQLite."""
    init_directories()
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        title TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('truong_khoa', 'ktv_truong', 'ktv')),
        folder_name TEXT NOT NULL,
        dob TEXT,
        phone TEXT,
        email TEXT,
        cchn TEXT,
        cchn_date TEXT,
        cchn_scope TEXT,
        education TEXT,
        specialty TEXT,
        status TEXT DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS positions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL CHECK(category IN ('blood', 'machine', 'warehouse', 'quality_2429', 'direct')),
        description TEXT,
        sort_order INTEGER DEFAULT 0
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        work_date TEXT NOT NULL,
        shift TEXT NOT NULL CHECK(shift IN ('sang', 'chieu', 'truc')),
        position_id INTEGER NOT NULL REFERENCES positions(id) ON DELETE CASCADE,
        user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        note TEXT,
        created_by INTEGER REFERENCES users(id),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(work_date, shift, position_id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leave_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        leave_date TEXT NOT NULL,
        leave_type TEXT NOT NULL CHECK(leave_type IN ('phep_nam', 'nghi_bu', 'di_hoc', 'viec_rieng')),
        shift TEXT DEFAULT 'all' CHECK(shift IN ('all', 'sang', 'chieu')),
        reason TEXT NOT NULL,
        status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected')),
        reviewed_by INTEGER REFERENCES users(id),
        review_note TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL CHECK(category IN ('phieu_kq_hen', 'so_sach_2429', 'bia_hanh_chinh')),
        code TEXT,
        title TEXT NOT NULL,
        file_name TEXT NOT NULL,
        file_ext TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_size INTEGER DEFAULT 0,
        version TEXT DEFAULT '1.0',
        description TEXT,
        uploaded_by INTEGER REFERENCES users(id),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS employee_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        doc_type TEXT NOT NULL CHECK(doc_type IN ('bang_cap', 'cchn', 'atsh', 'gksk', 'syll', 'mo_ta_cv', 'khac')),
        title TEXT NOT NULL,
        file_name TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_size INTEGER DEFAULT 0,
        uploaded_by INTEGER REFERENCES users(id),
        uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT NOT NULL,
        details TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS allowed_ips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ip_address TEXT UNIQUE NOT NULL,
        description TEXT,
        added_by TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS qaqc_store (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_key TEXT UNIQUE NOT NULL,
        data_json TEXT NOT NULL,
        version TEXT NOT NULL,
        updated_by TEXT,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS shift_handovers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        handover_date TEXT NOT NULL,
        shift_time TEXT NOT NULL,
        outgoing_user_id INTEGER,
        outgoing_name TEXT NOT NULL,
        incoming_user_id INTEGER,
        incoming_name TEXT NOT NULL,
        equipment_status TEXT,
        pending_samples TEXT,
        notes TEXT,
        created_by INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leave_adjustments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        year INTEGER NOT NULL,
        delta REAL NOT NULL,
        reason TEXT DEFAULT '',
        adjusted_by INTEGER REFERENCES users(id),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()

    _seed_users(cursor)
    _seed_positions(cursor)
    _seed_sample_schedules(cursor)
    _seed_documents_from_disk(cursor)
    _seed_employee_files_from_disk(cursor)
    _sync_real_inventory_20261125(cursor)
    _sync_staff_list_20261127(cursor)
    _sync_schedule_template_20261127(cursor)
    _sync_schedule_template_20261203(cursor)
    _sync_lm2_20261207(cursor)
    _sync_attendance_rules_20261207(cursor)
    _sync_schedule_20261207_final(cursor)
    _sync_schedule_20261207_3weeks(cursor)
    _sync_schedule_20261208_v2(cursor)
    _sync_schedule_20261209_v3(cursor)
    _sync_schedule_20261209_v4(cursor)
    _sync_schedule_20261210_w2(cursor)
    _seed_employee_files_from_disk(cursor)
    _sync_schedule_template_20261203(cursor)
    _sync_schedule_template_20261127(cursor)

    conn.commit()
    conn.close()

def _sync_real_inventory_20261125(cursor):
    """One-time sync: replace old inventory with exact 37 real stock-take items."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'real_inventory_sync'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261125_37items":
            return

        # Clear old inventory & forecasts (no chemicals, only real physical stock)
        try:
            cursor.execute("DELETE FROM inventory_forecasts")
        except Exception:
            pass
        cursor.execute("DELETE FROM inventory_items")

        real_items = [
            ("VT-001", "Cuvet chỉ (đông máu)", "vat_tu", "vỉ", "Vật tư tiêu hao xét nghiệm • 2 vĩ + 5 vĩ", "", "", None, "Nhiệt độ phòng", 7, 2, 0, 0, "Kho vật tư XN", ""),
            ("VT-002", "Lacet", "vat_tu", "cái", "Vật tư tiêu hao xét nghiệm • 150", "", "", None, "Nhiệt độ phòng", 150, 30, 0, 0, "Kho vật tư XN", "Kim trích máu (Lancet)"),
            ("VT-003", "Kim chích máu", "vat_tu", "cái", "Vật tư tiêu hao xét nghiệm • 47 + 17 = 64", "", "", None, "Nhiệt độ phòng", 64, 20, 0, 0, "Kho vật tư XN", ""),
            ("VT-004", "Đầu col có lọc", "vat_tu", "cái", "Vật tư tiêu hao xét nghiệm • 96 + 51 = 147", "", "", None, "Nhiệt độ phòng", 147, 50, 0, 0, "Kho vật tư XN", ""),
            ("VT-005", "Găng tay 75", "vat_tu", "đôi", "Găng tay & Bảo hộ • 50 đôi", "", "", None, "Nhiệt độ phòng", 50, 10, 0, 0, "Kho vật tư XN", ""),
            ("VT-006", "Găng tay VGlove", "vat_tu", "thùng", "Găng tay & Bảo hộ • 2 thùng (100 đôi)", "VGlove", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", "Tổng 100 đôi"),
            ("VT-007", "Đầu col có lọc 100-1000µl (Thùng)", "vat_tu", "thùng", "Vật tư tiêu hao xét nghiệm • 1 thùng", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-008", "Khẩu trang", "vat_tu", "bịch", "Găng tay & Bảo hộ • 3 bịch", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-009", "Găng tay size S không bột", "vat_tu", "hộp", "Găng tay & Bảo hộ • 2 hộp", "", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-010", "Găng tay size M không bột", "vat_tu", "hộp", "Găng tay & Bảo hộ • 1 hộp", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-011", "Găng tay size S có bột", "vat_tu", "hộp", "Găng tay & Bảo hộ • 3 hộp", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-012", "Ống Serum", "vat_tu", "vỉ", "Vật tư tiêu hao xét nghiệm • 15 vĩ", "", "", None, "Nhiệt độ phòng", 15, 3, 0, 0, "Kho vật tư XN", ""),
            ("VT-013", "Lam kính", "vat_tu", "hộp", "Vật tư tiêu hao xét nghiệm • 5 hộp", "", "", None, "Nhiệt độ phòng", 5, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-014", "Đầu col xanh", "vat_tu", "bịch", "Vật tư tiêu hao xét nghiệm • 3 bịch", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-015", "Đầu col trắng có khía", "vat_tu", "bịch", "Vật tư tiêu hao xét nghiệm • 1 bịch", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-016", "Cuvet miễn dịch", "vat_tu", "bịch", "Vật tư tiêu hao xét nghiệm • 3 bịch", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-017", "Đầu col có lọc 200µl", "vat_tu", "hộp", "Vật tư tiêu hao xét nghiệm • 2 hộp", "", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-018", "Đầu col có lọc 100-1000µl", "vat_tu", "hộp", "Vật tư tiêu hao xét nghiệm • 4 hộp + 1 hộp = 5 hộp", "", "", None, "Nhiệt độ phòng", 5, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-019", "Đầu col có lọc 1-200µl", "vat_tu", "hộp", "Vật tư tiêu hao xét nghiệm • 6 hộp + 4 hộp = 10 hộp", "", "", None, "Nhiệt độ phòng", 10, 2, 0, 0, "Kho vật tư XN", ""),
            ("VT-020", "Đầu col có lọc 200µl (zerotip)", "vat_tu", "hộp", "Vật tư tiêu hao xét nghiệm • 2 hộp (zerotip)", "", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-021", "Khay inox vuông", "vat_tu", "khay", "Dụng cụ y tế & Inox • 1 khay + 1 khay", "", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-022", "Hộp gòn", "vat_tu", "hộp", "Dụng cụ y tế & Inox • 2 hộp + 1 hộp", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-023", "Bình đựng pen", "vat_tu", "cây", "Dụng cụ y tế & Inox • 1 cây", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-024", "Kéo", "vat_tu", "cây", "Dụng cụ y tế & Inox • 1 cây", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-025", "Pen", "vat_tu", "cây", "Dụng cụ y tế & Inox • 3 cây", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-026", "Cây hốt rác", "vat_tu", "cây", "Vệ sinh & Hóa chất • 3 cây", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-027", "Chổi quét", "vat_tu", "cây", "Vệ sinh & Hóa chất • 3 cây", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-028", "Nước Javel", "vat_tu", "chai", "Vệ sinh & Hóa chất • 3 chai", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-029", "Cồn y tế", "vat_tu", "chai", "Vệ sinh & Hóa chất • 3 chai", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-030", "Kẹp, pen", "vat_tu", "cái", "Dụng cụ y tế & Inox • 3 cái mỗi loại + 2 cái nữa/loại = 5/5", "", "", None, "Nhiệt độ phòng", 10, 2, 0, 0, "Kho vật tư XN", "Mỗi loại 5 cái (Kẹp: 5, Pen: 5)"),
            ("VT-031", "Kính bảo vệ mắt", "vat_tu", "cái", "Găng tay & Bảo hộ • 5 cái", "", "", None, "Nhiệt độ phòng", 5, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-032", "Khẩu trang N95", "vat_tu", "túi", "Găng tay & Bảo hộ • 3 túi", "", "", None, "Nhiệt độ phòng", 3, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-033", "Tạp dề sử dụng 1 lần", "vat_tu", "cái", "Găng tay & Bảo hộ • 5 cái", "", "", None, "Nhiệt độ phòng", 5, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-034", "Khăn giấy", "vat_tu", "cây", "Vệ sinh & Hóa chất • 1 cây", "", "", None, "Nhiệt độ phòng", 1, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-035", "Khay inox lớn", "vat_tu", "cái", "Dụng cụ y tế & Inox • 2 cái", "", "", None, "Nhiệt độ phòng", 2, 1, 0, 0, "Kho vật tư XN", ""),
            ("VT-036", "Nón bao tóc", "vat_tu", "cái", "Găng tay & Bảo hộ • Chưa ghi số lượng", "", "", None, "Nhiệt độ phòng", 0, 1, 0, 0, "Kho vật tư XN", "Cần kiểm tra & bổ sung số lượng"),
            ("VT-037", "Giấy in nhiệt", "vat_tu", "cuộn", "Văn phòng & In ấn • 16 cuộn", "", "", None, "Nhiệt độ phòng", 16, 4, 0, 0, "Kho vật tư XN", ""),
        ]

        for item in real_items:
            cursor.execute("""
                INSERT INTO inventory_items (
                    code, name, category, unit, spec, manufacturer, lot_number,
                    expiry_date, storage_temp, quantity, min_stock, monthly_usage,
                    unit_price, location, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, item)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('real_inventory_sync', '{"count": 37}', '20261125_37items', 'system')
            ON CONFLICT(store_key) DO UPDATE SET
                data_json = excluded.data_json,
                version = excluded.version,
                updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync real inventory warning:", e)

def _sync_staff_list_20261127(cursor):
    """One-time sync: add 3 new staff members (total 7) and update phone numbers."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'staff_sync_20261127'")
        row = cursor.fetchone()
        current_ver = (dict(row).get("version") if hasattr(row, "keys") else row[0]) if row else None
        if current_ver == "20261127_7staff_ktv":
            return

        phone_updates = [
            ("0911761707", "le_dinh_tu"),
            ("0327087363", "nguyen_truong_duy"),
            ("0389948626", "le_phat_dai"),
            ("0325858123", "tong_mong_tien"),
        ]
        for phone, uname in phone_updates:
            cursor.execute(
                "UPDATE users SET phone = ?, status = 'active', updated_at = CURRENT_TIMESTAMP WHERE username = ?",
                (phone, uname),
            )

        default_pw = hash_password("123456")
        new_staff = [
            (
                "ly_thi_my_loan", default_pw, "Lý Thị Mỹ Loan",
                "Kỹ Thuật Viên Xét Nghiệm", "ktv", "Ly_Thi_My_Loan",
                "2001", "0364740976", "loan.lythimy@thienanhospital.vn",
                "", "", "", "", "Size đồng phục: M nữ"
            ),
            (
                "truong_huynh_anh_thu", default_pw, "Trương Huỳnh Anh Thư",
                "Kỹ Thuật Viên Xét Nghiệm", "ktv", "Truong_Huynh_Anh_Thu",
                "2000", "03773030260", "thu.truonghuynhanh@thienanhospital.vn",
                "", "", "", "", "Size đồng phục: M nữ • Nhận đồ rồi"
            ),
            (
                "phan_ngoc_nhu", default_pw, "Phan Ngọc Như",
                "Kỹ Thuật Viên Xét Nghiệm", "ktv", "Phan_Ngoc_Nhu",
                "1995", "0399496533", "nhu.phanngoc@thienanhospital.vn",
                "", "", "", "", "Size đồng phục: L nữ • Nhận đồ rồi"
            ),
        ]

        for member in new_staff:
            cursor.execute("SELECT id FROM users WHERE username = ?", (member[0],))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO users (
                        username, password_hash, full_name, title, role, folder_name,
                        dob, phone, email, cchn, cchn_date, cchn_scope, education, specialty
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, member)
            else:
                cursor.execute(
                    "UPDATE users SET title = ?, specialty = ?, status = 'active', updated_at = CURRENT_TIMESTAMP WHERE username = ?",
                    (member[3], member[13], member[0]),
                )

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('staff_sync_20261127', '{"count": 7}', '20261127_7staff_ktv', 'system')
            ON CONFLICT(store_key) DO UPDATE SET
                data_json = excluded.data_json,
                version = excluded.version,
                updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync staff list warning:", e)

def _sync_schedule_template_20261127(cursor):
    """One-time sync: update positions and seed weekly roster matching the department Excel template."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261127'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261127_v1":
            return

        cursor.execute("DELETE FROM schedules")
        cursor.execute("DELETE FROM positions")

        new_positions = [
            ("BLOOD_THUONG_1", "Phòng lấy máu Thường (Vị trí 1)", "blood", "(Xoay tua | Sáng: 1–2 vị trí | Chiều: 1 vị trí)", 1),
            ("BLOOD_THUONG_2", "Phòng lấy máu Thường (Vị trí 2 - Sáng)", "blood", "(Xoay tua | Tăng cường buổi Sáng 7h00 - 11h00)", 2),
            ("BLOOD_VIP", "Phòng lấy máu VIP / Cấp cứu", "blood", "(Xoay tua 1 vị trí cả ngày 7h00 - 15h00)", 3),
            ("MACH_1", "Phòng máy 1", "machine", "(Xoay tua toàn khoa | Sáng 7h00 - 11h00)", 10),
            ("MACH_2", "Phòng máy 2", "machine", "(Xoay tua toàn khoa | Sáng 7h00 - 11h00)", 11),
            ("MACH_SIGN_PM", "Vị trí ký tên 1 – Chiều", "machine", "(Xoay tua toàn khoa | Chiều 13h00 - 17h00)", 12),
            ("WAREHOUSE", "Kho Hóa chất & Vật tư tiêu hao", "warehouse", "CN. Lê Đình Tú & CN. Nguyễn Trường Duy kiểm kê tồn kho hàng ngày; dự trù hóa chất, vật tư phòng máy vào Thứ Năm", 20),
            ("QUALITY_2429", "Quản lý Sổ sách & Hồ sơ QĐ 2429", "quality_2429", "CN. Nguyễn Trường Duy phụ trách chung hồ sơ QLCL 2429; nhân sự đứng vị trí phòng máy chịu trách nhiệm ký sổ IQC/EQA, vận hành thiết bị và trả kết quả trong ca", 30),
            ("ON_DUTY", "Thường trực cấp cứu 24h", "direct", "Trực thường trực cấp cứu & trực đêm 24/24h", 40),
        ]
        cursor.executemany("""
            INSERT INTO positions (code, name, category, description, sort_order)
            VALUES (?, ?, ?, ?, ?)
        """, new_positions)

        cursor.execute("SELECT id, code FROM positions")
        pos_map = {}
        for r in cursor.fetchall():
            d = dict(r) if hasattr(r, "keys") else {"id": r[0], "code": r[1]}
            pos_map[d["code"]] = d["id"]

        cursor.execute("SELECT id, username FROM users")
        user_map = {}
        for r in cursor.fetchall():
            d = dict(r) if hasattr(r, "keys") else {"id": r[0], "username": r[1]}
            user_map[d["username"]] = d["id"]

        import datetime as _dt
        weekly_pattern = {
            ("BLOOD_THUONG_1", "sang"): [
                ("le_phat_dai", ""),
                ("ly_thi_my_loan", ""),
                ("ly_thi_my_loan", "CN. Lê Phát Đại nghỉ"),
                ("phan_ngoc_nhu", ""),
                ("le_dinh_tu", ""),
                ("nguyen_truong_duy", ""),
                ("phan_ngoc_nhu", ""),
            ],
            ("BLOOD_THUONG_2", "sang"): [
                ("truong_huynh_anh_thu", ""),
                ("tong_mong_tien", ""),
                (None, ""),
                ("tong_mong_tien", ""),
                ("truong_huynh_anh_thu", ""),
                ("ly_thi_my_loan", ""),
                ("truong_huynh_anh_thu", ""),
            ],
            ("BLOOD_THUONG_1", "chieu"): [
                ("le_phat_dai", ""),
                ("ly_thi_my_loan", ""),
                ("ly_thi_my_loan", ""),
                ("tong_mong_tien", ""),
                ("truong_huynh_anh_thu", ""),
                ("nguyen_truong_duy", ""),
                ("truong_huynh_anh_thu", ""),
            ],
            ("BLOOD_VIP", "sang"): [
                ("tong_mong_tien", ""),
                ("le_phat_dai", ""),
                ("truong_huynh_anh_thu", ""),
                ("ly_thi_my_loan", ""),
                ("nguyen_truong_duy", ""),
                ("le_dinh_tu", ""),
                ("le_dinh_tu", ""),
            ],
            ("MACH_1", "sang"): [
                ("le_dinh_tu", ""),
                ("nguyen_truong_duy", ""),
                ("phan_ngoc_nhu", ""),
                ("le_dinh_tu", ""),
                ("phan_ngoc_nhu", ""),
                ("phan_ngoc_nhu", ""),
                ("nguyen_truong_duy", ""),
            ],
            ("MACH_2", "sang"): [
                ("ly_thi_my_loan", ""),
                ("truong_huynh_anh_thu", ""),
                ("tong_mong_tien", ""),
                ("le_phat_dai", ""),
                ("tong_mong_tien", ""),
                ("truong_huynh_anh_thu", ""),
                ("ly_thi_my_loan", ""),
            ],
            ("MACH_SIGN_PM", "chieu"): [
                ("nguyen_truong_duy", ""),
                ("phan_ngoc_nhu", ""),
                ("le_dinh_tu", ""),
                ("nguyen_truong_duy", ""),
                ("le_phat_dai", ""),
                ("le_phat_dai", ""),
                ("tong_mong_tien", ""),
            ],
            ("ON_DUTY", "truc"): [
                ("le_dinh_tu", "Ra trực sáng T3"),
                ("nguyen_truong_duy", "Ra trực sáng T4"),
                ("truong_huynh_anh_thu", "Ra trực sáng T5"),
                ("ly_thi_my_loan", "Ra trực sáng T6"),
                ("tong_mong_tien", "Ra trực sáng T7"),
                ("le_phat_dai", "Ra trực sáng CN"),
                ("phan_ngoc_nhu", "Trực Chủ Nhật"),
            ],
        }

        week_mondays = ["2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]
        rows_to_insert = []
        for mon_str in week_mondays:
            mon_dt = _dt.datetime.strptime(mon_str, "%Y-%m-%d").date()
            for day_idx in range(7):
                d_str = (mon_dt + _dt.timedelta(days=day_idx)).strftime("%Y-%m-%d")
                for (pos_code, shift_name), day_list in weekly_pattern.items():
                    uname, note_txt = day_list[day_idx]
                    if not uname or uname not in user_map or pos_code not in pos_map:
                        continue
                    rows_to_insert.append((d_str, shift_name, pos_map[pos_code], user_map[uname], note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261127', '{"positions": 9}', '20261127_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET
                data_json = excluded.data_json,
                version = excluded.version,
                updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule template warning:", e)

def _sync_schedule_template_20261203(cursor):
    """One-time sync: update 12 positions and seed 12/12-27/12/2026 schedule."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261203'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261203_v1":
            return

        cursor.execute("DELETE FROM schedules")
        cursor.execute("DELETE FROM positions")

        new_positions = [
            ("LM1", "LM1 – Lấy máu Thường (Vị trí 1)", "blood", "(Lấy máu nguyên ngày; chiều gửi đồ hấp)", 1),
            ("LM2", "LM2 – Lấy máu Thường (Vị trí 2)", "blood", "(Sáng 6h00 đi lấy máu sớm, có KQ thì trả KQ; chiều về sớm)", 2),
            ("LM3", "LM3 – Lấy máu Phụ (Vị trí 3)", "blood", "(Lấy máu phụ, TN mẫu NT/Máu gửi lên PM; chiều lên PM học việc)", 3),
            ("QC_6AM", "Chạy QC đầu ngày (6h00)", "machine", "(Tua trực đêm 24/24 chạy QC luôn trước khi ra trực)", 10),
            ("PM1", "PM1 – Phòng máy 1", "machine", "(Theo dõi QC đạt không, nhập máy, giải quyết lỗi QC & chạy máy chính)", 11),
            ("PM2", "PM2 – Phòng máy 2 (Kiêm Vi sinh / KST)", "machine", "(Sáng chưa có mẫu xuống phụ LM, 9h lên PM chạy; có mẫu Vi sinh/KST lên làm ngay)", 12),
            ("SIGN", "Vị trí Ký tên (Ký duyệt & Điều phối tổng)", "machine", "(Xem xét ký in KQ & KQ gửi; theo dõi tổng, đem mẫu PK/khoa gửi qua cho PM)", 13),
            ("WAREHOUSE", "Kho Hóa chất & Vật tư tiêu hao", "warehouse", "Chiều Thứ 5 (13h00 - 16h00)", 20),
            ("QUALITY_2429", "Quản lý Sổ sách & Hồ sơ QLCL 2429, Hồ sơ ATSH", "warehouse", "Chiều (13h00 - 17h00)", 21),
            ("ON_DUTY", "Thường trực cấp cứu 24h", "direct", "(Chạy QC đầu ngày sáng hôm sau trước khi ra trực)", 30),
            ("OFF_24H", "Ra trực 24h (Nghỉ sau ca trực đêm)", "direct", "Ra trực 24h", 31),
            ("WEEKLY_COMP", "Nghỉ bù tuần 01 ngày (Do làm luôn Chủ Nhật)", "direct", "(7/7 nhân sự ai cũng được nghỉ bù 1 ngày/tuần)", 32),
        ]
        cursor.executemany("""
            INSERT INTO positions (code, name, category, description, sort_order)
            VALUES (?, ?, ?, ?, ?)
        """, new_positions)

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, nhu, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "phan_ngoc_nhu", "truong_huynh_anh_thu", "ly_thi_my_loan"

        entries = [
            # --- 12/12 - 13/12/2026 (Đợt mở cửa nhận bệnh) ---
            ("2026-12-12", "sang", "LM1", loan, ""), ("2026-12-13", "sang", "LM1", thu, ""),
            ("2026-12-12", "sang", "LM2", thu, "Chiều lên PM học việc"), ("2026-12-13", "sang", "LM2", tien, "Chiều lên PM học việc"),
            ("2026-12-12", "sang", "LM3", tien, "Chiều lên PM học việc"), ("2026-12-13", "sang", "LM3", loan, "Chiều lên PM học việc"),
            ("2026-12-12", "sang", "QC_6AM", duy, "CN. Nguyễn Trường Duy & CN. Phan Ngọc Như (Khởi động & chạy QC ngày đầu)"),
            ("2026-12-13", "sang", "QC_6AM", tu, "Tua trực T7 12/12 chạy QC trước khi ra trực"),
            ("2026-12-12", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Như (13h thay Duy PM1)"),
            ("2026-12-13", "sang", "PM1", nhu, ""),
            ("2026-12-12", "sang", "PM2", dai, ""), ("2026-12-13", "sang", "PM2", dai, ""),
            ("2026-12-12", "sang", "SIGN", tu, ""),
            ("2026-12-13", "sang", "SIGN", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Như (13h thay Duy ký tên; Đại hỗ trợ PM1)"),
            ("2026-12-12", "sang", "QUALITY_2429", duy, "Chiều CN. Như thay PM1; Thư, Tiền lên PM học việc"),
            ("2026-12-13", "sang", "QUALITY_2429", duy, "Chiều CN. Như thay ký tên; Tiền, Loan lên PM học việc"),
            ("2026-12-12", "truc", "ON_DUTY", tu, ""), ("2026-12-13", "truc", "ON_DUTY", duy, ""),
            ("2026-12-12", "truc", "OFF_24H", None, "Đủ 7/7 nhân sự khai trương"), ("2026-12-13", "truc", "OFF_24H", tu, ""),

            # --- Tuần 14/12 - 20/12/2026 ---
            ("2026-12-14", "sang", "LM1", thu, ""), ("2026-12-15", "sang", "LM1", dai, ""), ("2026-12-16", "sang", "LM1", loan, ""),
            ("2026-12-17", "sang", "LM1", tien, ""), ("2026-12-18", "sang", "LM1", tien, ""), ("2026-12-19", "sang", "LM1", dai, ""), ("2026-12-20", "sang", "LM1", loan, ""),
            ("2026-12-14", "sang", "LM2", tien, "Chiều lên PM học việc"), ("2026-12-15", "sang", "LM2", thu, "Chiều lên PM học việc"),
            ("2026-12-16", "sang", "LM2", tien, "Chiều lên PM học việc"), ("2026-12-17", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-18", "sang", "LM2", dai, "Chiều lên PM học việc"), ("2026-12-19", "sang", "LM2", thu, "Chiều lên PM học việc"), ("2026-12-20", "sang", "LM2", tien, "Chiều lên PM học việc"),
            ("2026-12-14", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-15", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-16", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-17", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-18", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-19", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-20", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-14", "sang", "QC_6AM", duy, "Tua trực CN 13/12 chạy QC đầu ngày"), ("2026-12-15", "sang", "QC_6AM", nhu, "Tua trực T2 14/12 chạy QC đầu ngày"),
            ("2026-12-16", "sang", "QC_6AM", duy, "Tua trực T3 15/12 chạy QC đầu ngày"), ("2026-12-17", "sang", "QC_6AM", nhu, "Tua trực T4 16/12 chạy QC đầu ngày"),
            ("2026-12-18", "sang", "QC_6AM", tu, "Tua trực T5 17/12 chạy QC đầu ngày"), ("2026-12-19", "sang", "QC_6AM", duy, "Tua trực T6 18/12 chạy QC đầu ngày"), ("2026-12-20", "sang", "QC_6AM", nhu, "Tua trực T7 19/12 chạy QC đầu ngày"),
            ("2026-12-14", "sang", "PM1", nhu, ""), ("2026-12-15", "sang", "PM1", loan, ""), ("2026-12-16", "sang", "PM1", nhu, ""),
            ("2026-12-17", "sang", "PM1", loan, ""), ("2026-12-18", "sang", "PM1", loan, ""), ("2026-12-19", "sang", "PM1", nhu, ""),
            ("2026-12-20", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Đại (13h thay Duy PM1; Tiền lên PM học việc)"),
            ("2026-12-14", "sang", "PM2", dai, ""), ("2026-12-15", "sang", "PM2", tu, ""), ("2026-12-16", "sang", "PM2", thu, ""),
            ("2026-12-17", "sang", "PM2", thu, ""), ("2026-12-18", "sang", "PM2", thu, ""), ("2026-12-19", "sang", "PM2", loan, ""), ("2026-12-20", "sang", "PM2", dai, ""),
            ("2026-12-14", "sang", "SIGN", tu, ""),
            ("2026-12-15", "sang", "SIGN", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Loan (13h hỗ trợ KQ; Thư lên PM học việc)"),
            ("2026-12-16", "sang", "SIGN", tu, ""), ("2026-12-17", "sang", "SIGN", tu, ""),
            ("2026-12-18", "sang", "SIGN", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Loan (13h hỗ trợ KQ; Đại lên PM học việc)"),
            ("2026-12-19", "sang", "SIGN", tu, ""), ("2026-12-20", "sang", "SIGN", tu, ""),
            ("2026-12-17", "sang", "WAREHOUSE", dai, "CN. Lê Phát Đại (Kiểm kê, dự trù) | CN. Lê Đình Tú (Duyệt kho)"),
            ("2026-12-14", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 13/12)"),
            ("2026-12-15", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-16", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 15/12)"),
            ("2026-12-17", "sang", "QUALITY_2429", None, "(Nghỉ bù tuần – Bù làm CN)"),
            ("2026-12-18", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-19", "sang", "QUALITY_2429", None, "(Ra trực đêm T6 18/12)"),
            ("2026-12-20", "sang", "QUALITY_2429", duy, "Chiều CN. Đại thay PM1; Tiền lên PM học việc"),
            ("2026-12-14", "truc", "ON_DUTY", nhu, ""), ("2026-12-15", "truc", "ON_DUTY", duy, ""), ("2026-12-16", "truc", "ON_DUTY", nhu, ""),
            ("2026-12-17", "truc", "ON_DUTY", tu, ""), ("2026-12-18", "truc", "ON_DUTY", duy, ""), ("2026-12-19", "truc", "ON_DUTY", nhu, ""), ("2026-12-20", "truc", "ON_DUTY", tu, ""),
            ("2026-12-14", "truc", "OFF_24H", duy, ""), ("2026-12-15", "truc", "OFF_24H", nhu, ""), ("2026-12-16", "truc", "OFF_24H", duy, ""),
            ("2026-12-17", "truc", "OFF_24H", nhu, ""), ("2026-12-18", "truc", "OFF_24H", tu, ""), ("2026-12-19", "truc", "OFF_24H", duy, ""), ("2026-12-20", "truc", "OFF_24H", nhu, ""),
            ("2026-12-14", "truc", "WEEKLY_COMP", loan, ""), ("2026-12-15", "truc", "WEEKLY_COMP", tien, ""), ("2026-12-16", "truc", "WEEKLY_COMP", dai, ""),
            ("2026-12-17", "truc", "WEEKLY_COMP", duy, ""), ("2026-12-18", "truc", "WEEKLY_COMP", nhu, ""), ("2026-12-19", "truc", "WEEKLY_COMP", tu, ""), ("2026-12-20", "truc", "WEEKLY_COMP", thu, ""),

            # --- Tuần 21/12 - 27/12/2026 ---
            ("2026-12-21", "sang", "LM1", thu, ""), ("2026-12-22", "sang", "LM1", dai, ""), ("2026-12-23", "sang", "LM1", loan, ""),
            ("2026-12-24", "sang", "LM1", thu, ""), ("2026-12-25", "sang", "LM1", tien, ""), ("2026-12-26", "sang", "LM1", thu, ""), ("2026-12-27", "sang", "LM1", tien, ""),
            ("2026-12-21", "sang", "LM2", tien, "Chiều lên PM học việc"), ("2026-12-22", "sang", "LM2", thu, "Chiều lên PM học việc"),
            ("2026-12-23", "sang", "LM2", tien, "Chiều lên PM học việc"), ("2026-12-24", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-25", "sang", "LM2", loan, "Chiều lên PM học việc"), ("2026-12-26", "sang", "LM2", tien, "Chiều lên PM học việc"), ("2026-12-27", "sang", "LM2", dai, "Chiều lên PM học việc"),
            ("2026-12-21", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-22", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-23", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-24", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-25", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-26", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"), ("2026-12-27", "sang", "LM3", None, "(Bỏ LM3 – Quân số 5 người)"),
            ("2026-12-21", "sang", "QC_6AM", tu, "Tua trực CN 20/12 chạy QC đầu ngày"), ("2026-12-22", "sang", "QC_6AM", tien, "Tua trực T2 21/12 chạy QC đầu ngày"),
            ("2026-12-23", "sang", "QC_6AM", dai, "Tua trực T3 22/12 chạy QC đầu ngày"), ("2026-12-24", "sang", "QC_6AM", duy, "Tua trực T4 23/12 chạy QC đầu ngày"),
            ("2026-12-25", "sang", "QC_6AM", nhu, "Tua trực T5 24/12 chạy QC đầu ngày"), ("2026-12-26", "sang", "QC_6AM", loan, "Tua trực T6 25/12 chạy QC đầu ngày"), ("2026-12-27", "sang", "QC_6AM", thu, "Tua trực T7 26/12 chạy QC đầu ngày"),
            ("2026-12-21", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Đại (13h thay Duy PM1; Tiền lên PM học việc)"),
            ("2026-12-22", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Loan (13h thay Duy PM1; Thư lên PM học việc)"),
            ("2026-12-23", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Như (13h thay Duy PM1; Tiền lên PM học việc)"),
            ("2026-12-24", "sang", "PM1", nhu, ""),
            ("2026-12-25", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Thư (13h thay Duy PM1; Loan lên PM học việc)"),
            ("2026-12-26", "sang", "PM1", duy, "Sáng: CN. Nguyễn Trường Duy | Chiều (13h): Như (13h thay Duy PM1; Tiền lên PM học việc)"),
            ("2026-12-27", "sang", "PM1", nhu, ""),
            ("2026-12-21", "sang", "PM2", dai, ""), ("2026-12-22", "sang", "PM2", loan, ""), ("2026-12-23", "sang", "PM2", nhu, ""),
            ("2026-12-24", "sang", "PM2", loan, ""), ("2026-12-25", "sang", "PM2", thu, ""), ("2026-12-26", "sang", "PM2", nhu, ""), ("2026-12-27", "sang", "PM2", loan, ""),
            ("2026-12-21", "sang", "SIGN", nhu, ""), ("2026-12-22", "sang", "SIGN", tu, ""), ("2026-12-23", "sang", "SIGN", tu, ""),
            ("2026-12-24", "sang", "SIGN", tu, ""), ("2026-12-25", "sang", "SIGN", dai, ""), ("2026-12-26", "sang", "SIGN", tu, ""), ("2026-12-27", "sang", "SIGN", tu, ""),
            ("2026-12-24", "sang", "WAREHOUSE", dai, "CN. Lê Phát Đại (Kiểm kê, dự trù) | CN. Lê Đình Tú (Duyệt kho)"),
            ("2026-12-21", "sang", "QUALITY_2429", duy, "Chiều CN. Đại thay PM1; Tiền lên PM học việc"),
            ("2026-12-22", "sang", "QUALITY_2429", duy, "Chiều CN. Loan thay PM1; Thư lên PM học việc"),
            ("2026-12-23", "sang", "QUALITY_2429", duy, "Chiều CN. Như thay PM1; Tiền lên PM học việc"),
            ("2026-12-24", "sang", "QUALITY_2429", None, "(Ra trực đêm T4 23/12)"),
            ("2026-12-25", "sang", "QUALITY_2429", duy, "Chiều CN. Thư thay PM1; Loan lên PM học việc"),
            ("2026-12-26", "sang", "QUALITY_2429", duy, "Chiều CN. Như thay PM1; Tiền lên PM học việc"),
            ("2026-12-27", "sang", "QUALITY_2429", None, "(Nghỉ bù tuần – Bù làm CN)"),
            ("2026-12-21", "truc", "ON_DUTY", tien, ""), ("2026-12-22", "truc", "ON_DUTY", dai, ""), ("2026-12-23", "truc", "ON_DUTY", duy, ""),
            ("2026-12-24", "truc", "ON_DUTY", nhu, ""), ("2026-12-25", "truc", "ON_DUTY", loan, ""), ("2026-12-26", "truc", "ON_DUTY", thu, ""), ("2026-12-27", "truc", "ON_DUTY", tu, ""),
            ("2026-12-21", "truc", "OFF_24H", tu, ""), ("2026-12-22", "truc", "OFF_24H", tien, ""), ("2026-12-23", "truc", "OFF_24H", dai, ""),
            ("2026-12-24", "truc", "OFF_24H", duy, ""), ("2026-12-25", "truc", "OFF_24H", nhu, ""), ("2026-12-26", "truc", "OFF_24H", loan, ""), ("2026-12-27", "truc", "OFF_24H", thu, ""),
            ("2026-12-21", "truc", "WEEKLY_COMP", loan, ""), ("2026-12-22", "truc", "WEEKLY_COMP", nhu, ""), ("2026-12-23", "truc", "WEEKLY_COMP", thu, ""),
            ("2026-12-24", "truc", "WEEKLY_COMP", tien, ""), ("2026-12-25", "truc", "WEEKLY_COMP", tu, ""), ("2026-12-26", "truc", "WEEKLY_COMP", dai, ""), ("2026-12-27", "truc", "WEEKLY_COMP", duy, ""),
        ]

        rows_to_insert = []
        for d_str, sh, pcode, uname, note_txt in entries:
            if pcode not in pos_map:
                continue
            uid = user_map.get(uname) if uname else None
            rows_to_insert.append((d_str, sh, pos_map[pcode], uid, note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261203', '{"positions": 12, "days": 16}', '20261203_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET
                data_json = excluded.data_json,
                version = excluded.version,
                updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule template 20261203 warning:", e)

def _sync_lm2_20261207(cursor):
    """Update LM2 to Sáng 6h00 - Chiều về sớm."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'lm2_sync_20261207'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261207_v1":
            return
        cursor.execute("UPDATE positions SET description = '(Sáng 6h00 đi lấy máu sớm, có KQ thì trả KQ; chiều về sớm)' WHERE code = 'LM2'")
        cursor.execute("UPDATE schedules SET note = 'Sáng 6h00 - Chiều về sớm' WHERE position_id IN (SELECT id FROM positions WHERE code = 'LM2') AND note = 'Chiều lên PM học việc'")
        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('lm2_sync_20261207', '{"lm2": "6h00-ve-som"}', '20261207_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync LM2 20261207 warning:", e)

def _sync_attendance_rules_20261207(cursor):
    """Update direct/off position labels to new hospital attendance codes (RT, O -> B)."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'attendance_rules_20261207'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261207_v1":
            return
        cursor.execute("UPDATE positions SET name = 'Thường trực cấp cứu 24h (RT)', description = 'Chấm công RT cho phiên trực 24h; T7/CN tính công bình thường' WHERE code = 'ON_DUTY'")
        cursor.execute("UPDATE positions SET name = 'Ra trực 24h – Chấm RT', description = 'Chấm RT cho phiên trực 24h' WHERE code = 'OFF_24H'")
        cursor.execute("UPDATE positions SET name = 'Ngày nghỉ trong tuần (O ➔ B)', description = 'Trong tuần chấm O, tuần sau chốt sổ chuyển B; không tính bù T7/CN, không nghỉ 2 ngày liên tiếp' WHERE code = 'WEEKLY_COMP'")
        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('attendance_rules_20261207', '{"codes": ["RT", "O->B"]}', '20261207_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync attendance rules 20261207 warning:", e)

def _sync_schedule_20261207_final(cursor):
    """Sync revised Dec 12-20 2026 schedule (including B & KL tracking)."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261207_final'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261207_final_v1":
            return

        cursor.execute("UPDATE positions SET name = 'Ngày nghỉ bù tuần trước (B) / Nghỉ KL', description = 'Chấm B / KL (Theo dõi O/B chuyển tuần sau)' WHERE code = 'WEEKLY_COMP'")
        cursor.execute("DELETE FROM schedules WHERE work_date >= '2026-12-12' AND work_date <= '2026-12-20'")

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, nhu, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "phan_ngoc_nhu", "truong_huynh_anh_thu", "ly_thi_my_loan"

        entries = [
            # LM1
            ("2026-12-12", "sang", "LM1", tien, ""), ("2026-12-13", "sang", "LM1", thu, ""),
            ("2026-12-14", "sang", "LM1", thu, ""), ("2026-12-15", "sang", "LM1", tien, ""),
            ("2026-12-16", "sang", "LM1", loan, ""), ("2026-12-17", "sang", "LM1", tien, ""),
            ("2026-12-18", "sang", "LM1", tien, ""), ("2026-12-19", "sang", "LM1", dai, ""), ("2026-12-20", "sang", "LM1", loan, ""),
            # LM2
            ("2026-12-12", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-13", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-14", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-15", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-16", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-17", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-18", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-19", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-20", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"),
            # LM3
            ("2026-12-12", "sang", "LM3", thu, "Sáng 7h-12h; mở cửa 7 người"),
            ("2026-12-13", "sang", "LM3", tien, "Sáng 7h-12h; quân số 6 người"),
            # QC_6AM
            ("2026-12-12", "sang", "QC_6AM", dai, "Đi sớm 6h00 khởi động máy & QC khai trương"),
            ("2026-12-13", "sang", "QC_6AM", tu, "Tua trực T7 12/12 chạy QC đầu ngày"),
            ("2026-12-14", "sang", "QC_6AM", duy, "Tua trực CN 13/12 chạy QC đầu ngày"),
            ("2026-12-15", "sang", "QC_6AM", nhu, "Tua trực T2 14/12 chạy QC đầu ngày"),
            ("2026-12-16", "sang", "QC_6AM", duy, "Tua trực T3 15/12 chạy QC đầu ngày"),
            ("2026-12-17", "sang", "QC_6AM", nhu, "Tua trực T4 16/12 chạy QC đầu ngày"),
            ("2026-12-18", "sang", "QC_6AM", duy, "Tua trực T5 17/12 chạy QC đầu ngày"),
            ("2026-12-19", "sang", "QC_6AM", tu, "Tua trực T6 18/12 chạy QC đầu ngày"),
            ("2026-12-20", "sang", "QC_6AM", nhu, "Tua trực T7 19/12 chạy QC đầu ngày"),
            # PM1
            ("2026-12-12", "sang", "PM1", dai, "Đi sớm 6h00 – PM1"), ("2026-12-13", "sang", "PM1", nhu, ""),
            ("2026-12-14", "sang", "PM1", nhu, ""), ("2026-12-15", "sang", "PM1", loan, ""),
            ("2026-12-16", "sang", "PM1", nhu, ""), ("2026-12-17", "sang", "PM1", loan, ""),
            ("2026-12-18", "sang", "PM1", loan, ""), ("2026-12-19", "sang", "PM1", nhu, ""), ("2026-12-20", "sang", "PM1", dai, ""),
            # PM2
            ("2026-12-12", "sang", "PM2", nhu, ""), ("2026-12-13", "sang", "PM2", dai, ""),
            ("2026-12-14", "sang", "PM2", dai, ""), ("2026-12-15", "sang", "PM2", tu, ""),
            ("2026-12-16", "sang", "PM2", tu, "Kiêm PM2 & Ký tên – 4 người"), ("2026-12-17", "sang", "PM2", thu, ""),
            ("2026-12-18", "sang", "PM2", thu, ""), ("2026-12-19", "sang", "PM2", loan, ""), ("2026-12-20", "sang", "PM2", thu, ""),
            # SIGN
            ("2026-12-12", "sang", "SIGN", tu, ""),
            ("2026-12-13", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-14", "sang", "SIGN", tu, ""),
            ("2026-12-15", "sang", "SIGN", duy, "Chiều: Loan hỗ trợ KQ; Thư học việc"),
            ("2026-12-16", "sang", "SIGN", tu, "Kiêm PM2 & Ký duyệt KQ"),
            ("2026-12-17", "sang", "SIGN", duy, "Chiều: Loan hỗ trợ KQ; Đại làm Kho"),
            ("2026-12-18", "sang", "SIGN", tu, ""),
            ("2026-12-19", "sang", "SIGN", duy, "Ký tên / giao ban T7; Như hỗ trợ ký tên"),
            ("2026-12-20", "sang", "SIGN", tu, ""),
            # WAREHOUSE
            ("2026-12-17", "sang", "WAREHOUSE", dai, "Kiểm kê, dự trù | Duy kiểm tra, trình Tú duyệt sáng T6"),
            # QUALITY_2429
            ("2026-12-12", "sang", "QUALITY_2429", duy, "Hỗ trợ vận hành khai trương & hồ sơ 2429"),
            ("2026-12-13", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-14", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 13/12)"),
            ("2026-12-15", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-16", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 15/12)"),
            ("2026-12-17", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-18", "sang", "QUALITY_2429", None, "(Ra trực đêm T5 17/12)"),
            ("2026-12-19", "sang", "QUALITY_2429", duy, "Sáng ký tên/giao ban; Chiều làm hồ sơ 2429"),
            ("2026-12-20", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            # ON_DUTY
            ("2026-12-12", "truc", "ON_DUTY", tu, ""), ("2026-12-13", "truc", "ON_DUTY", duy, ""),
            ("2026-12-14", "truc", "ON_DUTY", nhu, ""), ("2026-12-15", "truc", "ON_DUTY", duy, ""),
            ("2026-12-16", "truc", "ON_DUTY", nhu, ""), ("2026-12-17", "truc", "ON_DUTY", duy, ""),
            ("2026-12-18", "truc", "ON_DUTY", tu, ""), ("2026-12-19", "truc", "ON_DUTY", nhu, ""), ("2026-12-20", "truc", "ON_DUTY", tu, ""),
            # OFF_24H
            ("2026-12-12", "truc", "OFF_24H", None, "(Ngày đầu mở cửa)"),
            ("2026-12-13", "truc", "OFF_24H", tu, ""), ("2026-12-14", "truc", "OFF_24H", duy, ""),
            ("2026-12-15", "truc", "OFF_24H", nhu, ""), ("2026-12-16", "truc", "OFF_24H", duy, ""),
            ("2026-12-17", "truc", "OFF_24H", nhu, ""), ("2026-12-18", "truc", "OFF_24H", duy, ""),
            ("2026-12-19", "truc", "OFF_24H", tu, ""), ("2026-12-20", "truc", "OFF_24H", nhu, ""),
            # WEEKLY_COMP (B / KL)
            ("2026-12-12", "truc", "WEEKLY_COMP", None, "(7/7 nhân sự đi làm)"),
            ("2026-12-13", "truc", "WEEKLY_COMP", None, "(6 làm – 1 RT)"),
            ("2026-12-14", "truc", "WEEKLY_COMP", loan, "Chấm B"),
            ("2026-12-15", "truc", "WEEKLY_COMP", dai, "Chấm B"),
            ("2026-12-16", "truc", "WEEKLY_COMP", thu, "CN. Lê Phát Đại (Nghỉ KL) | Trương Huỳnh Anh Thư (Chấm B)"),
            ("2026-12-17", "truc", "WEEKLY_COMP", tu, "Chấm B"),
            ("2026-12-18", "truc", "WEEKLY_COMP", nhu, "Chấm B"),
            ("2026-12-19", "truc", "WEEKLY_COMP", tien, "Chấm B"),
            ("2026-12-20", "truc", "WEEKLY_COMP", duy, "Chấm B"),
        ]

        rows_to_insert = []
        for d_str, sh, pcode, uname, note_txt in entries:
            if pcode not in pos_map:
                continue
            uid = user_map.get(uname) if uname else None
            rows_to_insert.append((d_str, sh, pos_map[pcode], uid, note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261207_final', '{"days": 9}', '20261207_final_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261207 final warning:", e)

def _sync_schedule_20261207_3weeks(cursor):
    """Sync complete 3-week schedule (Dec 12 2026 - Jan 03 2027) matching the 10-position layout."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261207_3weeks'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261207_3w_v1":
            return

        cursor.execute("DELETE FROM schedules WHERE work_date >= '2026-12-12' AND work_date <= '2027-01-03'")
        cursor.execute("DELETE FROM positions WHERE code IN ('QC_6AM', 'WAREHOUSE')")
        cursor.execute("UPDATE positions SET name = 'Ngày nghỉ bù trong tuần (Chấm B / KL)', description = 'Chấm B / KL' WHERE code = 'WEEKLY_COMP'")

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, nhu, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "phan_ngoc_nhu", "truong_huynh_anh_thu", "ly_thi_my_loan"

        entries = [
            # === TUẦN 1 & MỞ CỬA (12/12 - 20/12/2026) ===
            ("2026-12-12", "sang", "LM1", tien, ""), ("2026-12-13", "sang", "LM1", thu, ""),
            ("2026-12-14", "sang", "LM1", thu, ""), ("2026-12-15", "sang", "LM1", tien, ""), ("2026-12-16", "sang", "LM1", loan, ""),
            ("2026-12-17", "sang", "LM1", tien, ""), ("2026-12-18", "sang", "LM1", tien, ""), ("2026-12-19", "sang", "LM1", dai, ""), ("2026-12-20", "sang", "LM1", loan, ""),
            ("2026-12-12", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-13", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-14", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-15", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-16", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-17", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-18", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-19", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-20", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-12", "sang", "LM3", thu, "Sáng 7h-12h; mở cửa 7 người"), ("2026-12-13", "sang", "LM3", tien, "Sáng 7h-12h; quân số 6 người"),
            ("2026-12-12", "sang", "PM1", dai, "Đi sớm 6h00 – PM1"), ("2026-12-13", "sang", "PM1", nhu, ""),
            ("2026-12-14", "sang", "PM1", nhu, ""), ("2026-12-15", "sang", "PM1", loan, ""), ("2026-12-16", "sang", "PM1", nhu, ""),
            ("2026-12-17", "sang", "PM1", loan, ""), ("2026-12-18", "sang", "PM1", loan, ""), ("2026-12-19", "sang", "PM1", nhu, ""), ("2026-12-20", "sang", "PM1", dai, ""),
            ("2026-12-12", "sang", "PM2", nhu, ""), ("2026-12-13", "sang", "PM2", dai, ""),
            ("2026-12-14", "sang", "PM2", dai, ""), ("2026-12-15", "sang", "PM2", tu, ""), ("2026-12-16", "sang", "PM2", tu, "Kiêm PM2 & Ký tên – 4 người"),
            ("2026-12-17", "sang", "PM2", thu, ""), ("2026-12-18", "sang", "PM2", thu, ""), ("2026-12-19", "sang", "PM2", loan, ""), ("2026-12-20", "sang", "PM2", thu, ""),
            ("2026-12-12", "sang", "SIGN", tu, "Đồng điều phối khai trương; Tú trực 24h"),
            ("2026-12-13", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-14", "sang", "SIGN", tu, ""), ("2026-12-15", "sang", "SIGN", duy, "Chiều: Loan hỗ trợ KQ; Thư học việc"),
            ("2026-12-16", "sang", "SIGN", tu, "Kiêm PM2 & Ký duyệt KQ"), ("2026-12-17", "sang", "SIGN", duy, "Chiều: Loan hỗ trợ KQ; Đại làm Kho"),
            ("2026-12-18", "sang", "SIGN", tu, ""), ("2026-12-19", "sang", "SIGN", duy, "Ký tên / giao ban T7 vì Tú RT"), ("2026-12-20", "sang", "SIGN", tu, ""),
            ("2026-12-12", "sang", "QUALITY_2429", duy, "Hỗ trợ vận hành khai trương & hồ sơ 2429"),
            ("2026-12-13", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-14", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 13/12)"),
            ("2026-12-15", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-16", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 15/12)"),
            ("2026-12-17", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-18", "sang", "QUALITY_2429", None, "(Ra trực đêm T5 17/12)"),
            ("2026-12-19", "sang", "QUALITY_2429", duy, "Sáng ký tên/giao ban; Chiều làm hồ sơ 2429"),
            ("2026-12-20", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2026-12-12", "truc", "ON_DUTY", tu, ""), ("2026-12-13", "truc", "ON_DUTY", duy, ""),
            ("2026-12-14", "truc", "ON_DUTY", nhu, ""), ("2026-12-15", "truc", "ON_DUTY", duy, ""), ("2026-12-16", "truc", "ON_DUTY", nhu, ""),
            ("2026-12-17", "truc", "ON_DUTY", duy, ""), ("2026-12-18", "truc", "ON_DUTY", tu, ""), ("2026-12-19", "truc", "ON_DUTY", nhu, ""), ("2026-12-20", "truc", "ON_DUTY", tu, ""),
            ("2026-12-12", "truc", "OFF_24H", None, "(Ngày đầu mở cửa)"), ("2026-12-13", "truc", "OFF_24H", tu, ""),
            ("2026-12-14", "truc", "OFF_24H", duy, ""), ("2026-12-15", "truc", "OFF_24H", nhu, ""), ("2026-12-16", "truc", "OFF_24H", duy, ""),
            ("2026-12-17", "truc", "OFF_24H", nhu, ""), ("2026-12-18", "truc", "OFF_24H", duy, ""), ("2026-12-19", "truc", "OFF_24H", tu, ""), ("2026-12-20", "truc", "OFF_24H", nhu, ""),
            ("2026-12-12", "truc", "WEEKLY_COMP", None, "(7/7 nhân sự đi làm)"), ("2026-12-13", "truc", "WEEKLY_COMP", None, "(6 làm – 1 RT)"),
            ("2026-12-14", "truc", "WEEKLY_COMP", loan, "Chấm B"), ("2026-12-15", "truc", "WEEKLY_COMP", dai, "Chấm B"),
            ("2026-12-16", "truc", "WEEKLY_COMP", thu, "CN. Lê Phát Đại (Nghỉ KL) | Trương Huỳnh Anh Thư (Chấm B)"),
            ("2026-12-17", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-18", "truc", "WEEKLY_COMP", nhu, "Chấm B"),
            ("2026-12-19", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2026-12-20", "truc", "WEEKLY_COMP", duy, "Chấm B"),

            # === TUẦN 2 (21/12 - 27/12/2026) ===
            ("2026-12-21", "sang", "LM1", thu, ""), ("2026-12-22", "sang", "LM1", tien, ""), ("2026-12-23", "sang", "LM1", tien, ""),
            ("2026-12-24", "sang", "LM1", thu, ""), ("2026-12-25", "sang", "LM1", tien, ""), ("2026-12-26", "sang", "LM1", tien, ""), ("2026-12-27", "sang", "LM1", tien, ""),
            ("2026-12-21", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-22", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-23", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-24", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-25", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-26", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-27", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-21", "sang", "PM1", loan, ""), ("2026-12-22", "sang", "PM1", nhu, ""), ("2026-12-23", "sang", "PM1", loan, ""),
            ("2026-12-24", "sang", "PM1", nhu, ""), ("2026-12-25", "sang", "PM1", nhu, ""), ("2026-12-26", "sang", "PM1", nhu, ""), ("2026-12-27", "sang", "PM1", nhu, ""),
            ("2026-12-21", "sang", "PM2", dai, ""), ("2026-12-22", "sang", "PM2", dai, ""), ("2026-12-23", "sang", "PM2", duy, ""),
            ("2026-12-24", "sang", "PM2", loan, ""), ("2026-12-25", "sang", "PM2", dai, ""), ("2026-12-26", "sang", "PM2", loan, ""), ("2026-12-27", "sang", "PM2", duy, ""),
            ("2026-12-21", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"), ("2026-12-22", "sang", "SIGN", tu, ""),
            ("2026-12-23", "sang", "SIGN", tu, "Ký tên & Trực 24h"), ("2026-12-24", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429 & kiểm kho"),
            ("2026-12-25", "sang", "SIGN", tu, ""), ("2026-12-26", "sang", "SIGN", duy, "Ký tên / giao ban T7; Chiều hồ sơ 2429"), ("2026-12-27", "sang", "SIGN", tu, ""),
            ("2026-12-21", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-22", "sang", "QUALITY_2429", None, "(Ra trực đêm T2 21/12)"),
            ("2026-12-23", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-24", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-25", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2026-12-26", "sang", "QUALITY_2429", duy, "Sáng ký tên/giao ban; Chiều hồ sơ 2429"),
            ("2026-12-27", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-21", "truc", "ON_DUTY", duy, ""), ("2026-12-22", "truc", "ON_DUTY", nhu, ""), ("2026-12-23", "truc", "ON_DUTY", tu, ""),
            ("2026-12-24", "truc", "ON_DUTY", thu, ""), ("2026-12-25", "truc", "ON_DUTY", dai, ""), ("2026-12-26", "truc", "ON_DUTY", loan, ""), ("2026-12-27", "truc", "ON_DUTY", tien, ""),
            ("2026-12-21", "truc", "OFF_24H", tu, ""), ("2026-12-22", "truc", "OFF_24H", duy, ""), ("2026-12-23", "truc", "OFF_24H", nhu, ""),
            ("2026-12-24", "truc", "OFF_24H", tu, ""), ("2026-12-25", "truc", "OFF_24H", thu, ""), ("2026-12-26", "truc", "OFF_24H", dai, ""), ("2026-12-27", "truc", "OFF_24H", loan, ""),
            ("2026-12-21", "truc", "WEEKLY_COMP", nhu, "Chấm B"), ("2026-12-22", "truc", "WEEKLY_COMP", loan, "Chấm B"), ("2026-12-23", "truc", "WEEKLY_COMP", thu, "Chấm B"),
            ("2026-12-24", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2026-12-25", "truc", "WEEKLY_COMP", duy, "Chấm B"), ("2026-12-26", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-27", "truc", "WEEKLY_COMP", dai, "Chấm B"),

            # === TUẦN 3 (28/12/2026 - 03/01/2027) ===
            ("2026-12-28", "sang", "LM1", dai, ""), ("2026-12-29", "sang", "LM1", thu, ""), ("2026-12-30", "sang", "LM1", tien, ""),
            ("2026-12-31", "sang", "LM1", thu, ""), ("2027-01-01", "sang", "LM1", tien, ""), ("2027-01-02", "sang", "LM1", tien, ""), ("2027-01-03", "sang", "LM1", thu, ""),
            ("2026-12-28", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-29", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-30", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-31", "sang", "LM2", dai, "Chiều làm Kho chốt tháng 13h-16h"),
            ("2027-01-01", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2027-01-02", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2027-01-03", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-28", "sang", "PM1", loan, ""), ("2026-12-29", "sang", "PM1", nhu, ""), ("2026-12-30", "sang", "PM1", nhu, ""),
            ("2026-12-31", "sang", "PM1", loan, ""), ("2027-01-01", "sang", "PM1", dai, ""), ("2027-01-02", "sang", "PM1", nhu, ""), ("2027-01-03", "sang", "PM1", dai, ""),
            ("2026-12-28", "sang", "PM2", duy, ""), ("2026-12-29", "sang", "PM2", dai, ""), ("2026-12-30", "sang", "PM2", loan, ""),
            ("2026-12-31", "sang", "PM2", duy, ""), ("2027-01-01", "sang", "PM2", thu, ""), ("2027-01-02", "sang", "PM2", dai, ""), ("2027-01-03", "sang", "PM2", duy, ""),
            ("2026-12-28", "sang", "SIGN", tu, ""), ("2026-12-29", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-30", "sang", "SIGN", tu, ""), ("2026-12-31", "sang", "SIGN", tu, "Ký tên, duyệt kho chốt tháng & Trực 24h"),
            ("2027-01-01", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429"), ("2027-01-02", "sang", "SIGN", tu, "Ký tên / giao ban T7 02/01"), ("2027-01-03", "sang", "SIGN", tu, ""),
            ("2026-12-28", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-29", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-30", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 29/12)"),
            ("2026-12-31", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều chốt sổ sách tháng 12"),
            ("2027-01-01", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2027-01-02", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2027-01-03", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-28", "truc", "ON_DUTY", loan, ""), ("2026-12-29", "truc", "ON_DUTY", duy, ""), ("2026-12-30", "truc", "ON_DUTY", nhu, ""),
            ("2026-12-31", "truc", "ON_DUTY", tu, ""), ("2027-01-01", "truc", "ON_DUTY", thu, ""), ("2027-01-02", "truc", "ON_DUTY", tien, ""), ("2027-01-03", "truc", "ON_DUTY", dai, ""),
            ("2026-12-28", "truc", "OFF_24H", tien, ""), ("2026-12-29", "truc", "OFF_24H", loan, ""), ("2026-12-30", "truc", "OFF_24H", duy, ""),
            ("2026-12-31", "truc", "OFF_24H", nhu, ""), ("2027-01-01", "truc", "OFF_24H", tu, ""), ("2027-01-02", "truc", "OFF_24H", thu, ""), ("2027-01-03", "truc", "OFF_24H", tien, ""),
            ("2026-12-28", "truc", "WEEKLY_COMP", thu, "Chấm B"), ("2026-12-29", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-30", "truc", "WEEKLY_COMP", dai, "Chấm B"),
            ("2026-12-31", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2027-01-01", "truc", "WEEKLY_COMP", nhu, "Nghỉ Lễ / B 01/01"), ("2027-01-02", "truc", "WEEKLY_COMP", duy, "Chấm B"), ("2027-01-03", "truc", "WEEKLY_COMP", loan, "Chấm B"),
        ]

        rows_to_insert = []
        for d_str, sh, pcode, uname, note_txt in entries:
            if pcode not in pos_map:
                continue
            uid = user_map.get(uname) if uname else None
            rows_to_insert.append((d_str, sh, pos_map[pcode], uid, note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261207_3weeks', '{"days": 23}', '20261207_3w_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261207 3weeks warning:", e)

def _sync_schedule_20261208_v2(cursor):
    """Restore Thursday WAREHOUSE row and apply Dec 19-20 swap (Duy B on T7 19/12, Tien B on CN 20/12)."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261208_v2'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261208_v2":
            return

        cursor.execute("SELECT id FROM positions WHERE code = 'WAREHOUSE'")
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO positions (code, name, category, description, sort_order)
                VALUES ('WAREHOUSE', 'Kho Hóa chất & Vật tư tiêu hao', 'warehouse', 'Chiều Thứ 5 (13h00 - 16h00)', 20)
            """)

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, thu = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "truong_huynh_anh_thu"

        updates = [
            # Restore Thursday WAREHOUSE entries
            ("2026-12-17", "sang", "WAREHOUSE", dai, "Kiểm kê, dự trù | Duy kiểm tra, trình Tú duyệt sáng T6"),
            ("2026-12-24", "sang", "WAREHOUSE", dai, "Kiểm kê, dự trù | Duy kiểm tra, trình Tú duyệt T6"),
            ("2026-12-31", "sang", "WAREHOUSE", dai, "Kiểm kê chốt tháng 12 | CN. Lê Đình Tú duyệt kho"),
            # Dec 12 SIGN note
            ("2026-12-12", "sang", "SIGN", tu, "CN. Lê Đình Tú & CN. Nguyễn Trường Duy (Đồng điều phối khai trương; Tú trực 24h)"),
            # Dec 19 (T7) swap: Duy nghỉ B, Tiền ký tên
            ("2026-12-19", "sang", "SIGN", tien, ""),
            ("2026-12-19", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2026-12-19", "truc", "WEEKLY_COMP", duy, "Chấm B"),
            # Dec 20 (CN) swap: Tiền nghỉ B, Thư LM2, Duy PM2 & 2429
            ("2026-12-20", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-20", "sang", "PM2", duy, ""),
            ("2026-12-20", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ 2429"),
            ("2026-12-20", "truc", "WEEKLY_COMP", tien, "Chấm B"),
        ]

        for d_str, sh, pcode, uname, note_txt in updates:
            if pcode not in pos_map:
                continue
            pid = pos_map[pcode]
            uid = user_map.get(uname) if uname else None
            cursor.execute("DELETE FROM schedules WHERE work_date = ? AND shift = ? AND position_id = ?", (d_str, sh, pid))
            cursor.execute("""
                INSERT INTO schedules (work_date, shift, position_id, user_id, note)
                VALUES (?, ?, ?, ?, ?)
            """, (d_str, sh, pid, uid, note_txt))

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261208_v2', '{"updated": 11}', '20261208_v2', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261208 v2 warning:", e)

def _sync_schedule_20261209_v3(cursor):
    """Sync rebalanced 3-week schedule (Dec 12 2026 - Jan 03 2027, 0 RT->B errors, balanced PM)."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261209_v3'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261209_v3":
            return

        cursor.execute("DELETE FROM schedules WHERE work_date >= '2026-12-12' AND work_date <= '2027-01-03'")

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, nhu, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "phan_ngoc_nhu", "truong_huynh_anh_thu", "ly_thi_my_loan"

        entries = [
            # === TUẦN 1 & MỞ CỬA (12/12 - 20/12/2026) ===
            ("2026-12-12", "sang", "LM1", tien, ""), ("2026-12-13", "sang", "LM1", thu, ""),
            ("2026-12-14", "sang", "LM1", loan, ""), ("2026-12-15", "sang", "LM1", loan, ""), ("2026-12-16", "sang", "LM1", tien, ""),
            ("2026-12-17", "sang", "LM1", thu, ""), ("2026-12-18", "sang", "LM1", dai, ""), ("2026-12-19", "sang", "LM1", loan, ""), ("2026-12-20", "sang", "LM1", dai, ""),
            ("2026-12-12", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-13", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-14", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-15", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-16", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-17", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-18", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-19", "sang", "LM2", thu, "Sáng 6h-12h"), ("2026-12-20", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-12", "sang", "LM3", thu, "Sáng 7h-12h; mở cửa 7 người"), ("2026-12-13", "sang", "LM3", tien, "Sáng 7h-12h; quân số 6 người"),
            ("2026-12-12", "sang", "PM1", nhu, "Đi sớm 6h00 – PM1"), ("2026-12-13", "sang", "PM1", nhu, ""),
            ("2026-12-14", "sang", "PM1", nhu, ""), ("2026-12-15", "sang", "PM1", tu, ""), ("2026-12-16", "sang", "PM1", nhu, ""),
            ("2026-12-17", "sang", "PM1", nhu, ""), ("2026-12-18", "sang", "PM1", loan, ""), ("2026-12-19", "sang", "PM1", dai, ""), ("2026-12-20", "sang", "PM1", thu, ""),
            ("2026-12-12", "sang", "PM2", dai, ""), ("2026-12-13", "sang", "PM2", dai, ""),
            ("2026-12-14", "sang", "PM2", thu, ""), ("2026-12-15", "sang", "PM2", tien, ""),
            ("2026-12-17", "sang", "PM2", loan, ""), ("2026-12-18", "sang", "PM2", duy, ""), ("2026-12-19", "sang", "PM2", tien, ""), ("2026-12-20", "sang", "PM2", tu, ""),
            ("2026-12-12", "sang", "SIGN", tu, "Đồng điều phối khai trương; Tú trực 24h"),
            ("2026-12-13", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-14", "sang", "SIGN", tu, ""),
            ("2026-12-15", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-16", "sang", "SIGN", tu, ""), ("2026-12-17", "sang", "SIGN", duy, ""),
            ("2026-12-18", "sang", "SIGN", tu, "Ký tên & Trực 24h"), ("2026-12-19", "sang", "SIGN", nhu, ""),
            ("2026-12-20", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-12", "sang", "QUALITY_2429", duy, "Hỗ trợ vận hành khai trương & hồ sơ 2429"),
            ("2026-12-13", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ 2429"),
            ("2026-12-14", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 13/12)"),
            ("2026-12-15", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-16", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 15/12)"),
            ("2026-12-17", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-18", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-19", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2026-12-20", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-12", "truc", "ON_DUTY", tu, ""), ("2026-12-13", "truc", "ON_DUTY", duy, ""),
            ("2026-12-14", "truc", "ON_DUTY", nhu, ""), ("2026-12-15", "truc", "ON_DUTY", duy, ""), ("2026-12-16", "truc", "ON_DUTY", tien, ""),
            ("2026-12-17", "truc", "ON_DUTY", nhu, ""), ("2026-12-18", "truc", "ON_DUTY", tu, ""), ("2026-12-19", "truc", "ON_DUTY", loan, ""), ("2026-12-20", "truc", "ON_DUTY", duy, ""),
            ("2026-12-12", "truc", "OFF_24H", None, "(Ngày đầu mở cửa)"), ("2026-12-13", "truc", "OFF_24H", tu, ""),
            ("2026-12-14", "truc", "OFF_24H", duy, ""), ("2026-12-15", "truc", "OFF_24H", nhu, ""), ("2026-12-16", "truc", "OFF_24H", duy, ""),
            ("2026-12-17", "truc", "OFF_24H", tien, ""), ("2026-12-18", "truc", "OFF_24H", nhu, ""), ("2026-12-19", "truc", "OFF_24H", tu, ""), ("2026-12-20", "truc", "OFF_24H", loan, ""),
            ("2026-12-12", "truc", "WEEKLY_COMP", None, "(7/7 nhân sự đi làm)"), ("2026-12-13", "truc", "WEEKLY_COMP", None, "(6 làm – 1 RT)"),
            ("2026-12-14", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2026-12-15", "truc", "WEEKLY_COMP", dai, "Chấm B"),
            ("2026-12-16", "truc", "WEEKLY_COMP", loan, "CN. Lê Phát Đại (Nghỉ KL) | Lý Thị Mỹ Loan (Chấm B)"),
            ("2026-12-17", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-18", "truc", "WEEKLY_COMP", thu, "Chấm B"),
            ("2026-12-19", "truc", "WEEKLY_COMP", duy, "Chấm B"), ("2026-12-20", "truc", "WEEKLY_COMP", nhu, "Chấm B"),

            # === TUẦN 2 (21/12 - 27/12/2026) ===
            ("2026-12-21", "sang", "LM1", nhu, ""), ("2026-12-22", "sang", "LM1", tien, ""), ("2026-12-23", "sang", "LM1", tien, ""),
            ("2026-12-24", "sang", "LM1", thu, ""), ("2026-12-25", "sang", "LM1", thu, ""), ("2026-12-26", "sang", "LM1", thu, ""), ("2026-12-27", "sang", "LM1", loan, ""),
            ("2026-12-21", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-22", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-23", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-24", "sang", "LM2", dai, "Chiều làm Kho 13h-16h"),
            ("2026-12-25", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-26", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-27", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-21", "sang", "PM1", loan, ""), ("2026-12-22", "sang", "PM1", dai, ""), ("2026-12-23", "sang", "PM1", thu, ""),
            ("2026-12-24", "sang", "PM1", nhu, ""), ("2026-12-25", "sang", "PM1", tien, ""), ("2026-12-26", "sang", "PM1", dai, ""), ("2026-12-27", "sang", "PM1", thu, ""),
            ("2026-12-21", "sang", "PM2", tien, ""), ("2026-12-22", "sang", "PM2", nhu, ""), ("2026-12-23", "sang", "PM2", loan, ""),
            ("2026-12-24", "sang", "PM2", duy, ""), ("2026-12-25", "sang", "PM2", duy, ""), ("2026-12-26", "sang", "PM2", loan, ""), ("2026-12-27", "sang", "PM2", tien, ""),
            ("2026-12-21", "sang", "SIGN", tu, ""), ("2026-12-22", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"),
            ("2026-12-23", "sang", "SIGN", tu, ""), ("2026-12-24", "sang", "SIGN", tu, ""),
            ("2026-12-25", "sang", "SIGN", tu, "Ký tên & Trực 24h"), ("2026-12-26", "sang", "SIGN", duy, "Ký tên / giao ban T7; Chiều hồ sơ 2429"), ("2026-12-27", "sang", "SIGN", tu, ""),
            ("2026-12-24", "sang", "WAREHOUSE", dai, "Kiểm kê, dự trù | CN. Lê Đình Tú duyệt kho"),
            ("2026-12-21", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 20/12)"),
            ("2026-12-22", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-23", "sang", "QUALITY_2429", None, "(Ra trực đêm T3 22/12)"),
            ("2026-12-24", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-25", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-26", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-27", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2026-12-21", "truc", "ON_DUTY", loan, ""), ("2026-12-22", "truc", "ON_DUTY", duy, ""), ("2026-12-23", "truc", "ON_DUTY", tien, ""),
            ("2026-12-24", "truc", "ON_DUTY", nhu, ""), ("2026-12-25", "truc", "ON_DUTY", tu, ""), ("2026-12-26", "truc", "ON_DUTY", dai, ""), ("2026-12-27", "truc", "ON_DUTY", thu, ""),
            ("2026-12-21", "truc", "OFF_24H", duy, ""), ("2026-12-22", "truc", "OFF_24H", loan, ""), ("2026-12-23", "truc", "OFF_24H", duy, ""),
            ("2026-12-24", "truc", "OFF_24H", tien, ""), ("2026-12-25", "truc", "OFF_24H", nhu, ""), ("2026-12-26", "truc", "OFF_24H", tu, ""), ("2026-12-27", "truc", "OFF_24H", dai, ""),
            ("2026-12-21", "truc", "WEEKLY_COMP", thu, "Chấm B"), ("2026-12-22", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-23", "truc", "WEEKLY_COMP", nhu, "Chấm B"),
            ("2026-12-24", "truc", "WEEKLY_COMP", loan, "Chấm B"), ("2026-12-25", "truc", "WEEKLY_COMP", dai, "Chấm B"), ("2026-12-26", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2026-12-27", "truc", "WEEKLY_COMP", duy, "Chấm B"),

            # === TUẦN 3 (28/12/2026 - 03/01/2027) ===
            ("2026-12-28", "sang", "LM1", dai, ""), ("2026-12-29", "sang", "LM1", nhu, ""), ("2026-12-30", "sang", "LM1", nhu, ""),
            ("2026-12-31", "sang", "LM1", thu, ""), ("2027-01-01", "sang", "LM1", tien, ""), ("2027-01-02", "sang", "LM1", loan, ""), ("2027-01-03", "sang", "LM1", dai, ""),
            ("2026-12-28", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2026-12-29", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-30", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-31", "sang", "LM2", dai, "Chiều làm Kho chốt tháng 13h-16h"),
            ("2027-01-01", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2027-01-02", "sang", "LM2", tien, "Sáng 6h00 - Chiều về sớm"), ("2027-01-03", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-28", "sang", "PM1", nhu, ""), ("2026-12-29", "sang", "PM1", loan, ""), ("2026-12-30", "sang", "PM1", dai, ""),
            ("2026-12-31", "sang", "PM1", tien, ""), ("2027-01-01", "sang", "PM1", nhu, ""), ("2027-01-02", "sang", "PM1", thu, ""), ("2027-01-03", "sang", "PM1", tien, ""),
            ("2026-12-28", "sang", "PM2", duy, ""), ("2026-12-29", "sang", "PM2", thu, ""), ("2026-12-30", "sang", "PM2", tu, ""),
            ("2026-12-31", "sang", "PM2", loan, ""), ("2027-01-01", "sang", "PM2", duy, ""), ("2027-01-02", "sang", "PM2", dai, ""), ("2027-01-03", "sang", "PM2", loan, ""),
            ("2026-12-28", "sang", "SIGN", tu, ""), ("2026-12-29", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429"),
            ("2026-12-30", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429; Trực 24h"), ("2026-12-31", "sang", "SIGN", tu, "Ký tên & duyệt kho chốt tháng 12"),
            ("2027-01-01", "sang", "SIGN", tu, ""), ("2027-01-02", "sang", "SIGN", tu, "Ký tên / giao ban T7 02/01 & Trực 24h"), ("2027-01-03", "sang", "SIGN", duy, "Sáng ký tên; Chiều hồ sơ 2429"),
            ("2026-12-31", "sang", "WAREHOUSE", dai, "Kiểm kê chốt tháng 12 | CN. Lê Đình Tú duyệt kho"),
            ("2026-12-28", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-29", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-30", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-31", "sang", "QUALITY_2429", None, "(Ra trực đêm T4 30/12)"),
            ("2027-01-01", "sang", "QUALITY_2429", duy, "Sáng PM2; Chiều làm hồ sơ QLCL 2429"),
            ("2027-01-02", "sang", "QUALITY_2429", None, "(Nghỉ bù B tuần trước)"),
            ("2027-01-03", "sang", "QUALITY_2429", duy, "Sáng ký tên; Chiều làm hồ sơ QLCL 2429"),
            ("2026-12-28", "truc", "ON_DUTY", dai, ""), ("2026-12-29", "truc", "ON_DUTY", loan, ""), ("2026-12-30", "truc", "ON_DUTY", duy, ""),
            ("2026-12-31", "truc", "ON_DUTY", thu, ""), ("2027-01-01", "truc", "ON_DUTY", nhu, ""), ("2027-01-02", "truc", "ON_DUTY", tu, ""), ("2027-01-03", "truc", "ON_DUTY", tien, ""),
            ("2026-12-28", "truc", "OFF_24H", thu, ""), ("2026-12-29", "truc", "OFF_24H", dai, ""), ("2026-12-30", "truc", "OFF_24H", loan, ""),
            ("2026-12-31", "truc", "OFF_24H", duy, ""), ("2027-01-01", "truc", "OFF_24H", thu, ""), ("2027-01-02", "truc", "OFF_24H", nhu, ""), ("2027-01-03", "truc", "OFF_24H", tu, ""),
            ("2026-12-28", "truc", "WEEKLY_COMP", loan, "Chấm B"), ("2026-12-29", "truc", "WEEKLY_COMP", tu, "Chấm B"), ("2026-12-30", "truc", "WEEKLY_COMP", tien, "Chấm B"),
            ("2026-12-31", "truc", "WEEKLY_COMP", nhu, "Chấm B"), ("2027-01-01", "truc", "WEEKLY_COMP", dai, "Nghỉ Lễ / B 01/01"), ("2027-01-02", "truc", "WEEKLY_COMP", duy, "Chấm B"), ("2027-01-03", "truc", "WEEKLY_COMP", thu, "Chấm B"),
        ]

        rows_to_insert = []
        for d_str, sh, pcode, uname, note_txt in entries:
            if pcode not in pos_map:
                continue
            uid = user_map.get(uname) if uname else None
            rows_to_insert.append((d_str, sh, pos_map[pcode], uid, note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261209_v3', '{"days": 23}', '20261209_v3', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261209 v3 warning:", e)

def _sync_schedule_20261209_v4(cursor):
    """Apply final Dec 16, 18, 20 swaps matching the X1/X2/T24/RT/B/KL attendance sheet."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261209_v4'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261209_v4":
            return

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "truong_huynh_anh_thu", "ly_thi_my_loan"

        updates = [
            ("2026-12-16", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-18", "sang", "LM1", loan, ""),
            ("2026-12-18", "sang", "PM1", duy, ""),
            ("2026-12-18", "sang", "PM2", dai, ""),
            ("2026-12-20", "sang", "PM1", tu, ""),
            ("2026-12-20", "sang", "PM2", thu, ""),
        ]
        for d_str, sh, pcode, uname, note_txt in updates:
            if pcode not in pos_map:
                continue
            pid = pos_map[pcode]
            uid = user_map.get(uname)
            cursor.execute("DELETE FROM schedules WHERE work_date = ? AND shift = ? AND position_id = ?", (d_str, sh, pid))
            cursor.execute("""
                INSERT INTO schedules (work_date, shift, position_id, user_id, note)
                VALUES (?, ?, ?, ?, ?)
            """, (d_str, sh, pid, uid, note_txt))

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261209_v4', '{"swaps": 6}', '20261209_v4', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261209 v4 warning:", e)

def _sync_schedule_20261210_w2(cursor):
    """Sync updated Week 2 (Dec 21-27 2026): CN. Tu off 24h duty, Loan B on 25/12."""
    try:
        cursor.execute("SELECT version FROM qaqc_store WHERE store_key = 'schedule_sync_20261210_w2'")
        row = cursor.fetchone()
        if row and (dict(row).get("version") if hasattr(row, "keys") else row[0]) == "20261210_w2_v1":
            return

        cursor.execute("DELETE FROM schedules WHERE work_date >= '2026-12-21' AND work_date <= '2026-12-27'")

        cursor.execute("SELECT id, code FROM positions")
        pos_map = { (dict(r) if hasattr(r, "keys") else {"code": r[1]})["code"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }
        cursor.execute("SELECT id, username FROM users")
        user_map = { (dict(r) if hasattr(r, "keys") else {"username": r[1]})["username"]: (dict(r) if hasattr(r, "keys") else {"id": r[0]})["id"] for r in cursor.fetchall() }

        tu, duy, dai, tien, nhu, thu, loan = "le_dinh_tu", "nguyen_truong_duy", "le_phat_dai", "tong_mong_tien", "phan_ngoc_nhu", "truong_huynh_anh_thu", "ly_thi_my_loan"

        entries = [
            # LM1 (7h-16h)
            ("2026-12-21", "sang", "LM1", nhu, ""), ("2026-12-22", "sang", "LM1", dai, ""), ("2026-12-23", "sang", "LM1", loan, ""),
            ("2026-12-24", "sang", "LM1", loan, ""), ("2026-12-25", "sang", "LM1", tien, ""), ("2026-12-26", "sang", "LM1", tien, ""), ("2026-12-27", "sang", "LM1", tien, ""),
            # LM2 (6h-12h)
            ("2026-12-21", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-22", "sang", "LM2", nhu, "Sáng 6h00 - Chiều về sớm"),
            ("2026-12-23", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"), ("2026-12-24", "sang", "LM2", dai, "Sáng LM2, chiều kiểm kê Kho"),
            ("2026-12-25", "sang", "LM2", thu, "Sáng 6h00 - Chiều về sớm"), ("2026-12-26", "sang", "LM2", loan, "Sáng 6h00 - Chiều về sớm"), ("2026-12-27", "sang", "LM2", dai, "Sáng 6h00 - Chiều về sớm"),
            # PM1
            ("2026-12-21", "sang", "PM1", tu, ""), ("2026-12-22", "sang", "PM1", loan, ""), ("2026-12-23", "sang", "PM1", tu, ""),
            ("2026-12-24", "sang", "PM1", tu, ""), ("2026-12-25", "sang", "PM1", duy, ""), ("2026-12-26", "sang", "PM1", duy, ""), ("2026-12-27", "sang", "PM1", nhu, ""),
            # PM2
            ("2026-12-21", "sang", "PM2", thu, ""), ("2026-12-22", "sang", "PM2", tien, ""), ("2026-12-23", "sang", "PM2", nhu, ""),
            ("2026-12-24", "sang", "PM2", thu, ""), ("2026-12-25", "sang", "PM2", dai, ""), ("2026-12-26", "sang", "PM2", thu, ""), ("2026-12-27", "sang", "PM2", loan, ""),
            # SIGN (Ký tên)
            ("2026-12-21", "sang", "SIGN", tien, ""), ("2026-12-22", "sang", "SIGN", tu, ""), ("2026-12-23", "sang", "SIGN", duy, ""),
            ("2026-12-24", "sang", "SIGN", nhu, ""), ("2026-12-25", "sang", "SIGN", tu, ""), ("2026-12-26", "sang", "SIGN", tu, ""), ("2026-12-27", "sang", "SIGN", duy, ""),
            # WAREHOUSE
            ("2026-12-24", "sang", "WAREHOUSE", dai, "Sáng LM2, chiều kiểm kê Kho"),
            # QUALITY_2429
            ("2026-12-21", "sang", "QUALITY_2429", None, "(Ra trực đêm CN 20/12)"),
            ("2026-12-22", "sang", "QUALITY_2429", None, "(Nghỉ bù B)"),
            ("2026-12-23", "sang", "QUALITY_2429", duy, "Phụ trách hồ sơ QLCL 2429 buổi chiều"),
            ("2026-12-24", "sang", "QUALITY_2429", None, "(Ra trực đêm T4 23/12)"),
            ("2026-12-25", "sang", "QUALITY_2429", duy, "Phụ trách hồ sơ QLCL 2429 buổi chiều"),
            ("2026-12-26", "sang", "QUALITY_2429", duy, "Phụ trách hồ sơ QLCL 2429 buổi chiều"),
            ("2026-12-27", "sang", "QUALITY_2429", duy, "Phụ trách hồ sơ QLCL 2429 buổi chiều"),
            # ON_DUTY (T24 — Bỏ CN. Tú không trực)
            ("2026-12-21", "truc", "ON_DUTY", thu, ""), ("2026-12-22", "truc", "ON_DUTY", tien, ""), ("2026-12-23", "truc", "ON_DUTY", duy, ""),
            ("2026-12-24", "truc", "ON_DUTY", nhu, ""), ("2026-12-25", "truc", "ON_DUTY", dai, ""), ("2026-12-26", "truc", "ON_DUTY", thu, ""), ("2026-12-27", "truc", "ON_DUTY", duy, ""),
            # OFF_24H (RT)
            ("2026-12-21", "truc", "OFF_24H", duy, ""), ("2026-12-22", "truc", "OFF_24H", thu, ""), ("2026-12-23", "truc", "OFF_24H", tien, ""),
            ("2026-12-24", "truc", "OFF_24H", duy, ""), ("2026-12-25", "truc", "OFF_24H", nhu, ""), ("2026-12-26", "truc", "OFF_24H", dai, ""), ("2026-12-27", "truc", "OFF_24H", thu, ""),
            # WEEKLY_COMP (B)
            ("2026-12-21", "truc", "WEEKLY_COMP", dai, "Chấm B"), ("2026-12-22", "truc", "WEEKLY_COMP", duy, "Chấm B"), ("2026-12-23", "truc", "WEEKLY_COMP", thu, "Chấm B"),
            ("2026-12-24", "truc", "WEEKLY_COMP", tien, "Chấm B"), ("2026-12-25", "truc", "WEEKLY_COMP", loan, "Chấm B"), ("2026-12-26", "truc", "WEEKLY_COMP", nhu, "Chấm B"), ("2026-12-27", "truc", "WEEKLY_COMP", tu, "Chấm B"),
        ]

        rows_to_insert = []
        for d_str, sh, pcode, uname, note_txt in entries:
            if pcode not in pos_map:
                continue
            uid = user_map.get(uname) if uname else None
            rows_to_insert.append((d_str, sh, pos_map[pcode], uid, note_txt))

        cursor.executemany("""
            INSERT INTO schedules (work_date, shift, position_id, user_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, rows_to_insert)

        cursor.execute("""
            INSERT INTO qaqc_store (store_key, data_json, version, updated_by)
            VALUES ('schedule_sync_20261210_w2', '{"week": "2026-12-21"}', '20261210_w2_v1', 'system')
            ON CONFLICT(store_key) DO UPDATE SET version = excluded.version, updated_at = CURRENT_TIMESTAMP
        """)
    except Exception as e:
        print("Sync schedule 20261210 w2 warning:", e)

def _seed_users(cursor):
    """Seed the 4 personnel of the department."""
    cursor.execute("SELECT COUNT(*) FROM users")
    first_res = cursor.fetchone()
    count = first_res[0] if first_res else 0
    if count > 0:
        return

    default_pw = hash_password("123456")
    staff_list = [
        (
            "le_dinh_tu", default_pw, "CN. Lê Đình Tú",
            "Trưởng Khoa Xét Nghiệm", "truong_khoa", "Le_Dinh_Tu",
            "1988-06-15", "0908123456", "tu.ledinh@thienanhospital.vn",
            "006321/VL-CCHN", "2017-08-10", "Chuyên khoa Xét nghiệm y học",
            "Cử nhân / Bác sĩ Xét nghiệm", "Phụ trách chuyên môn, duyệt kết quả & Quản lý chất lượng"
        ),
        (
            "nguyen_truong_duy", default_pw, "CN. Nguyễn Trường Duy",
            "Kỹ Thuật Viên Trưởng", "ktv_truong", "Nguyen_Truong_Duy",
            "1992-03-10", "0939112233", "duy.nguyen@thienanhospital.vn",
            "005891/VL-CCHN", "2019-04-12", "Kỹ thuật viên Xét nghiệm y học",
            "Cử nhân Xét nghiệm Y học", "Quản lý điều hành khoa, xếp lịch trực, thiết bị & ATSH"
        ),
        (
            "le_phat_dai", default_pw, "CN. Lê Phát Đại",
            "Kỹ Thuật Viên Xét Nghiệm", "ktv", "Le_Phat_Dai",
            "1996-08-20", "0918556677", "dai.lephat@thienanhospital.vn",
            "008452/VL-CCHN", "2022-03-15", "Kỹ thuật viên Xét nghiệm",
            "Cử nhân Xét nghiệm Y học", "Vận hành phòng máy Hóa sinh - Huyết học, Lấy máu"
        ),
        (
            "tong_mong_tien", default_pw, "CN. Tống Mọng Tiền",
            "KTV Lấy Máu & Test Nhanh", "ktv", "Tong_Mong_Tien",
            "1998-10-12", "0972445566", "tien.tongmong@thienanhospital.vn",
            "009124/VL-CCHN", "2023-05-20", "Kỹ thuật viên Xét nghiệm",
            "Cử nhân Xét nghiệm Y học", "Tiếp nhận bệnh phẩm, Lấy máu ngoại trú & Test nhanh"
        ),
    ]

    cursor.executemany("""
    INSERT INTO users (
        username, password_hash, full_name, title, role, folder_name,
        dob, phone, email, cchn, cchn_date, cchn_scope, education, specialty
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, staff_list)

def _seed_positions(cursor):
    """Seed department work positions."""
    cursor.execute("SELECT COUNT(*) FROM positions")
    first_res = cursor.fetchone()
    count = first_res[0] if first_res else 0
    if count > 0:
        return

    positions = [
        ("BLOOD_1", "Bàn lấy máu 01 (Ngoại trú)", "blood", "Tiếp nhận & Lấy máu bệnh nhân ngoại trú thường", 1),
        ("BLOOD_2", "Bàn lấy máu 02 (Khám SK - Đoàn)", "blood", "Lấy máu đoàn khám sức khỏe công ty, trường học", 2),
        ("BLOOD_3", "Bàn lấy máu 03 (Nhi - Phụ sản)", "blood", "Lấy máu trẻ nhỏ, phụ nữ mang thai, ưu tiên cao", 3),
        ("BLOOD_4", "Bàn lấy máu 04 (VIP / Cấp cứu)", "blood", "Lấy máu khu khám VIP, khách hẹn trước & cấp cứu", 4),
        ("MACH_HEM", "Phòng máy Huyết học", "machine", "Vận hành máy tổng phân tích tế bào máu Celldiff 580", 10),
        ("MACH_BIO", "Phòng máy Sinh hóa - Miễn dịch", "machine", "Vận hành hệ thống Monarch 1000/600, xét nghiệm hóa sinh", 11),
        ("MACH_COAG", "Phòng máy Đông máu", "machine", "Vận hành máy đo đông máu tự động Thrombo, PT, APTT, Fibrinogen", 12),
        ("MACH_ELEC", "Phòng máy Điện giải", "machine", "Vận hành máy điện giải đồ Na+, K+, Cl-, Ca++", 13),
        ("MACH_URI", "Phòng Nước tiểu & Test nhanh", "machine", "Vận hành máy phân tích 10-14 thông số nước tiểu, test nhanh", 14),
        ("WAREHOUSE", "Kho Hóa chất & Vật tư tiêu hao", "warehouse", "Kiểm kê, xuất nhập tồn hóa chất, chuẩn bị vật tư lấy máu", 20),
        ("QUALITY_2429", "Quản lý Sổ sách & Hồ sơ 2429", "quality_2429", "Ghi chép nhiệt độ phòng/tủ lạnh, kiểm soát IQC/EQC, bảo dưỡng", 30),
        ("ON_DUTY", "Thường trực cấp cứu 24h", "direct", "Phụ trách xét nghiệm cấp cứu ban đêm và trực ngày nghỉ", 40),
    ]

    cursor.executemany("""
    INSERT INTO positions (code, name, category, description, sort_order)
    VALUES (?, ?, ?, ?, ?)
    """, positions)

def _seed_sample_schedules(cursor):
    """Seed sample assignments for current week so schedule is immediately visible."""
    cursor.execute("SELECT COUNT(*) FROM schedules")
    first_res = cursor.fetchone()
    count = first_res[0] if first_res else 0
    if count > 0:
        return

    cursor.execute("SELECT id, username FROM users")
    users = {row["username"]: row["id"] for row in cursor.fetchall()}

    cursor.execute("SELECT id, code FROM positions")
    positions = {row["code"]: row["id"] for row in cursor.fetchall()}

    admin_id = users.get("le_dinh_tu", 1)
    today = datetime.date.today()
    assignments = [
        ("sang", "BLOOD_1", "le_phat_dai"),
        ("sang", "BLOOD_2", "tong_mong_tien"),
        ("sang", "BLOOD_3", "le_phat_dai"),
        ("sang", "BLOOD_4", "tong_mong_tien"),
        ("sang", "MACH_HEM", "le_phat_dai"),
        ("sang", "MACH_BIO", "le_phat_dai"),
        ("sang", "MACH_COAG", "tong_mong_tien"),
        ("sang", "MACH_URI", "tong_mong_tien"),
        ("sang", "WAREHOUSE", "nguyen_truong_duy"),
        ("sang", "QUALITY_2429", "nguyen_truong_duy"),
        ("sang", "ON_DUTY", "le_dinh_tu"),
        ("chieu", "BLOOD_1", "tong_mong_tien"),
        ("chieu", "BLOOD_2", "le_phat_dai"),
        ("chieu", "BLOOD_3", "tong_mong_tien"),
        ("chieu", "BLOOD_4", "le_phat_dai"),
        ("chieu", "MACH_HEM", "le_phat_dai"),
        ("chieu", "MACH_BIO", "le_phat_dai"),
        ("chieu", "MACH_COAG", "tong_mong_tien"),
        ("chieu", "MACH_URI", "tong_mong_tien"),
        ("chieu", "WAREHOUSE", "nguyen_truong_duy"),
        ("chieu", "QUALITY_2429", "nguyen_truong_duy"),
        ("chieu", "ON_DUTY", "le_dinh_tu"),
        ("truc", "ON_DUTY", "nguyen_truong_duy"),
    ]

    for d in range(7):
        cur_date = (today + datetime.timedelta(days=d)).strftime("%Y-%m-%d")
        for shift, pos_code, uname in assignments:
            pos_id = positions.get(pos_code)
            u_id = users.get(uname)
            if pos_id and u_id:
                try:
                    cursor.execute("""
                    INSERT INTO schedules (work_date, shift, position_id, user_id, created_by)
                    VALUES (?, ?, ?, ?, ?)
                    """, (cur_date, shift, pos_id, u_id, admin_id))
                except Exception:
                    pass

def _seed_documents_from_disk(cursor):
    """Scan disk and register forms if on local drive."""
    try:
        cursor.execute("SELECT COUNT(*) FROM documents")
        first_res = cursor.fetchone()
        count = first_res[0] if first_res else 0
        if count > 0:
            return

        doc_meta = [
            ("01_PHIEU_HEN_TRA_KET_QUA_XET_NGHIEM", "phieu_kq_hen", "PH-XN-01", "Phiếu Hẹn Trả Kết Quả Xét Nghiệm"),
            ("02_PHIEU_KET_QUA_TEST_NHANH_TONG_HOP_16_THONG_SO", "phieu_kq_hen", "KQ-TN-16TS", "Phiếu Kết Quả Test Nhanh Tổng Hợp 16 Thông Số"),
            ("03_PHIEU_KET_QUA_TEST_NHANH_TIEN_PHAU_DONG_MAU", "phieu_kq_hen", "KQ-TN-TPDM", "Phiếu Kết Quả Test Nhanh Tiền Phẫu & Đông Máu"),
            ("04_PHIEU_KET_QUA_TEST_NHANH_KSK_XUAT_KHAU_LAO_DONG", "phieu_kq_hen", "KQ-KSK-XKLĐ", "Phiếu Kết Quả Test Nhanh Khám Sức Khỏe XKLĐ"),
            ("05_PHIEU_KET_QUA_TEST_HOI_THO_HP_C13_C14", "phieu_kq_hen", "KQ-HP-C13C14", "Phiếu Kết Quả Test Hơi Thở HP (C13 / C14)"),
            ("06_PHIEU_KET_QUA_HUYET_TRANG_SOI_TUOI_NHUOM_SOI", "phieu_kq_hen", "KQ-HT-STNS", "Phiếu Kết Quả Huyết Trắng Soi Tươi & Nhuộm Soi"),
            ("08_SO_THEO_DOI_GIAO_NHAN_MAU_BENH_PHAM", "so_sach_2429", "XN.QTQL.5.08", "Sổ Theo Dõi Giao Nhận Mẫu Bệnh Phẩm"),
            ("09_SO_THEO_DOI_NHIET_DO_DO_AM_PHONG_XET_NGHIEM", "so_sach_2429", "XN.QTQL.5.12", "Sổ Theo Dõi Nhiệt Độ & Độ Ẩm Phòng Xét Nghiệm"),
            ("10_SO_THEO_DOI_NHIET_DO_TU_LANH_LUU_MAU_2_8_DO_C", "so_sach_2429", "XN.QTQL.5.13", "Sổ Theo Dõi Nhiệt Độ Tủ Lạnh Lưu Mẫu 2 - 8°C"),
            ("11_PHIEU_THEO_DOI_KHU_NHIEM_TRANG_THIET_BI", "so_sach_2429", "K47-QTQL-27", "Phiếu Theo Dõi Khử Nhiễm Trang Thiết Bị Hằng Ngày"),
            ("12_NHAT_KY_VAN_HANH_BAO_DUONG_THIET_BI_HANG_NGAY", "so_sach_2429", "K47-QTQL-42", "Nhật Ký Vận Hành & Bảo Dưỡng Thiết Bị Hằng Ngày"),
            ("13_BIEN_BAN_THANH_HUY_HOA_CHAT_VA_MAU_BENH_PHAM", "so_sach_2429", "K47-QTQL-50", "Biên Bản Thanh Hủy Hóa Chất & Mẫu Bệnh Phẩm Quá Hạn"),
            ("07_BAN_GIAO_VA_BAO_CAO_THUONG_TRUC_GIAO_BAN", "bia_hanh_chinh", "PL-HC-07", "Bản Giao Ban & Báo Cáo Thường Trực"),
            ("14_DON_XIN_NGHI_PHEP_NGHI_BU_DOI_CA", "bia_hanh_chinh", "PL8", "Đơn Xin Nghỉ Phép / Nghỉ Bù / Đổi Ca"),
            ("15_BANG_KIEM_DINH_HUONG_NHAN_VIEN_MOI_BM02", "bia_hanh_chinh", "BM02-NS", "Bảng Kiểm Định Hướng Nhân Viên Mới"),
            ("TRON_BO_BIEU_MAU_IN_SAN_KHOA_XET_NGHIEM", "bia_hanh_chinh", "BIA-TRON-BO", "Trọn Bộ Bìa Hồ Sơ & Biểu Mẫu In Sẵn Khoa Xét Nghiệm"),
        ]

        cat_folders = {
            "phieu_kq_hen": BIEU_MAU_PHIEU_KQ,
            "so_sach_2429": BIEU_MAU_2429,
            "bia_hanh_chinh": BIEU_MAU_HANH_CHINH,
        }

        for base_name, cat, code, title in doc_meta:
            folder = cat_folders.get(cat)
            if not folder or not folder.exists():
                continue
            for ext in ["docx", "pdf"]:
                f_name = f"{base_name}.{ext}"
                f_path = folder / f_name
                if f_path.exists():
                    size = f_path.stat().st_size
                    cursor.execute("""
                    INSERT INTO documents (
                        category, code, title, file_name, file_ext, file_path, file_size, version, description
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '1.0', ?)
                    """, (cat, code, f"{title} ({ext.upper()})", f_name, ext, str(f_path), size, f"Biểu mẫu chuẩn Khoa Xét nghiệm - BV Thiên Ân Viễn Đông ({ext.upper()})"))
    except Exception:
        pass

def _seed_employee_files_from_disk(cursor):
    """Scan HO_SO_DIR and sync personal staff profile files into employee_files."""
    try:
        cursor.execute("SELECT id, folder_name FROM users")
        users = cursor.fetchall()
        for u in users:
            ud = dict(u) if hasattr(u, "keys") else {"id": u[0], "folder_name": u[1]}
            u_id = ud["id"]
            folder_name = ud["folder_name"]
            u_dir = HO_SO_DIR / folder_name
            if not u_dir.exists():
                continue
            for f in sorted(u_dir.iterdir()):
                if not f.is_file() or f.name.startswith("~$"):
                    continue
                fname_low = f.name.lower()
                if "mo_ta_cong_viec" in fname_low:
                    doc_type, title = "mo_ta_cv", f"Bản mô tả công việc ({f.name})"
                elif "ly_lich_ca_nhan" in fname_low:
                    doc_type, title = "syll", f"Lý lịch cá nhân ({f.name})"
                elif "ho_so_ly_lich" in fname_low:
                    doc_type, title = "syll", f"Hồ sơ lý lịch gốc ({f.name})"
                else:
                    doc_type, title = "khac", f"Hồ sơ đính kèm ({f.name})"

                cursor.execute(
                    "SELECT id FROM employee_files WHERE user_id = ? AND file_name = ?",
                    (u_id, f.name)
                )
                existing = cursor.fetchone()
                if not existing:
                    cursor.execute("""
                        INSERT INTO employee_files (
                            user_id, doc_type, title, file_name, file_path, file_size
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    """, (u_id, doc_type, title, f.name, str(f), f.stat().st_size))
                else:
                    ex_id = (dict(existing) if hasattr(existing, "keys") else {"id": existing[0]})["id"]
                    cursor.execute(
                        "UPDATE employee_files SET file_path = ?, file_size = ? WHERE id = ?",
                        (str(f), f.stat().st_size, ex_id)
                    )
    except Exception as e:
        print("Seed employee files warning:", e)
