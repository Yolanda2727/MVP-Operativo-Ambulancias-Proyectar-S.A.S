# app.py
# MVP Streamlit para IPS de ambulancias: Despacho + Flota + Checklist + Incidentes + Dashboard
# Base de datos: SQLite (local). Ideal para demo y piloto. En producción: Postgres + roles + auditoría.

import streamlit as st
import sqlite3
from datetime import datetime, timedelta
import pandas as pd

APP_TITLE = "MVP Operativo – Ambulancias Proyectar S.A.S."
COMPANY = "AMBULANCIAS PROYECTAR S.A.S."
NIT = "900412760"
CITY = "Valledupar, Cesar"

DB_PATH = "ambulancias_proyectar_mvp.db"

# -------------------------
# Helpers: DB
# -------------------------
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db(conn: sqlite3.Connection):
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS ambulances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        type TEXT NOT NULL,               -- TAB/TAM/Medicalizada
        status TEXT NOT NULL,             -- Disponible/En servicio/Mantenimiento/Fuera de servicio
        last_km INTEGER DEFAULT 0,
        notes TEXT,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS crews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT NOT NULL,               -- Conductor/Paramedico/Medico/Enfermeria/Coordinador
        phone TEXT,
        active INTEGER DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_code TEXT UNIQUE NOT NULL,
        requested_at TEXT NOT NULL,
        priority TEXT NOT NULL,           -- P1/P2/P3
        requester_name TEXT,
        requester_phone TEXT,
        pickup_address TEXT NOT NULL,
        pickup_ref TEXT,
        destination_address TEXT NOT NULL,
        destination_ref TEXT,
        service_type TEXT NOT NULL,       -- Urgencia/Traslado/Interhospitalario/Domiciliario
        notes TEXT,
        status TEXT NOT NULL,             -- Nuevo/Asignado/En camino/En escena/Trasladando/Cerrado/Cancelado
        ambulance_id INTEGER,
        crew_lead_id INTEGER,
        assigned_at TEXT,
        departed_at TEXT,
        arrived_scene_at TEXT,
        departed_scene_at TEXT,
        arrived_destination_at TEXT,
        closed_at TEXT,
        FOREIGN KEY(ambulance_id) REFERENCES ambulances(id) ON DELETE SET NULL,
        FOREIGN KEY(crew_lead_id) REFERENCES crews(id) ON DELETE SET NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS maintenance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ambulance_id INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        maint_type TEXT NOT NULL,         -- Preventivo/Correctivo
        due_date TEXT,
        km_due INTEGER,
        status TEXT NOT NULL,             -- Programado/En proceso/Finalizado
        cost_cop REAL DEFAULT 0,
        provider TEXT,
        notes TEXT,
        FOREIGN KEY(ambulance_id) REFERENCES ambulances(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS checklists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        patient_id TEXT,
        patient_age INTEGER,
        sex TEXT,                         -- M/F/O
        chief_complaint TEXT,
        vitals_hr INTEGER,
        vitals_rr INTEGER,
        vitals_spo2 INTEGER,
        vitals_ta TEXT,
        vitals_temp REAL,
        interventions TEXT,
        signed_by TEXT,
        FOREIGN KEY(request_id) REFERENCES requests(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        category TEXT NOT NULL,           -- TI/Despacho/Flota/Usuarios/Reportes
        priority TEXT NOT NULL,           -- P1/P2/P3
        title TEXT NOT NULL,
        description TEXT,
        status TEXT NOT NULL,             -- Abierto/En proceso/Resuelto/Cerrado
        owner TEXT,                       -- responsable
        closed_at TEXT
    );
    """)

    conn.commit()

def seed_demo_data(conn):
    cur = conn.cursor()

    # ambulances
    cur.execute("SELECT COUNT(*) FROM ambulances;")
    if cur.fetchone()[0] == 0:
        now = datetime.now().isoformat()
        cur.executemany("""
            INSERT INTO ambulances(code,type,status,last_km,notes,created_at)
            VALUES(?,?,?,?,?,?)
        """, [
            ("AP-TAB-01", "TAB", "Disponible", 120000, "Oxígeno y monitor ok", now),
            ("AP-TAM-02", "TAM", "En servicio", 90000, "Revisión frenos reciente", now),
            ("AP-MED-03", "Medicalizada", "Mantenimiento", 150000, "Preventivo programado", now),
        ])

    # crews
    cur.execute("SELECT COUNT(*) FROM crews;")
    if cur.fetchone()[0] == 0:
        now = datetime.now().isoformat()
        cur.executemany("""
            INSERT INTO crews(name,role,phone,active,created_at)
            VALUES(?,?,?,?,?)
        """, [
            ("Juan Pérez", "Conductor", "3000000001", 1, now),
            ("Laura Gómez", "Enfermeria", "3000000002", 1, now),
            ("Carlos Martínez", "Paramedico", "3000000003", 1, now),
            ("Dra. Ana Ruiz", "Medico", "3000000004", 1, now),
        ])

    # requests (some demo)
    cur.execute("SELECT COUNT(*) FROM requests;")
    if cur.fetchone()[0] == 0:
        now = datetime.now()
        def rc(i): return f"REQ-{now.strftime('%Y%m%d')}-{i:03d}"
        cur.executemany("""
            INSERT INTO requests(
                request_code, requested_at, priority, requester_name, requester_phone,
                pickup_address, pickup_ref, destination_address, destination_ref,
                service_type, notes, status
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            (rc(1), (now - timedelta(minutes=35)).isoformat(), "P1", "Central", "3001112222",
             "Barrio X - Calle 10 # 5-20", "Frente a tienda", "Clínica Y", "Urgencias",
             "Urgencia", "Dolor torácico", "Asignado"),
            (rc(2), (now - timedelta(hours=2)).isoformat(), "P2", "IPS Z", "3003334444",
             "Hospital A", "Entrada principal", "Hospital B", "UCI",
             "Interhospitalario", "Paciente estable", "Cerrado"),
        ])

    conn.commit()

def query_df(conn, q, params=()):
    return pd.read_sql_query(q, conn, params=params)

def exec_sql(conn, q, params=()):
    cur = conn.cursor()
    cur.execute(q, params)
    conn.commit()
    return cur.lastrowid

# -------------------------
# UI
# -------------------------
st.set_page_config(page_title=APP_TITLE, layout="wide")

conn = get_conn()
init_db(conn)
seed_demo_data(conn)

st.title(APP_TITLE)
st.caption(f"{COMPANY} | NIT {NIT} | {CITY}")

with st.sidebar:
    st.header("Módulos")
    module = st.radio(
        "Ir a:",
        ["Dashboard", "Despacho (Solicitudes)", "Flota (Ambulancias)", "Mantenimientos", "Checklist prehospitalario", "Mesa de ayuda (Tickets)", "Configuración / Demo"]
    )

# -------------------------
# Dashboard
# -------------------------
if module == "Dashboard":
    st.subheader("Tablero operativo (KPIs)")

    # KPIs: total requests last 24h, avg dispatch time (assigned - requested), open P1, ambulance availability
    df_req = query_df(conn, "SELECT * FROM requests;")
    if len(df_req) == 0:
        st.info("No hay solicitudes registradas.")
        st.stop()

    df_req["requested_at"] = pd.to_datetime(df_req["requested_at"], errors="coerce")
    df_req["assigned_at"] = pd.to_datetime(df_req["assigned_at"], errors="coerce")
    df_req["departed_at"] = pd.to_datetime(df_req["departed_at"], errors="coerce")
    df_req["closed_at"] = pd.to_datetime(df_req["closed_at"], errors="coerce")

    last24 = df_req[df_req["requested_at"] >= (pd.Timestamp.now() - pd.Timedelta(hours=24))]
    total_24h = len(last24)

    # Dispatch time: assigned - requested
    disp = df_req.dropna(subset=["assigned_at"])
    if len(disp) > 0:
        disp["dispatch_min"] = (disp["assigned_at"] - disp["requested_at"]).dt.total_seconds() / 60
        avg_dispatch = float(disp["dispatch_min"].clip(lower=0).mean())
    else:
        avg_dispatch = None

    open_p1 = len(df_req[(df_req["priority"] == "P1") & (df_req["status"].isin(["Nuevo", "Asignado", "En camino", "En escena", "Trasladando"]))])

    df_amb = query_df(conn, "SELECT * FROM ambulances;")
    available = len(df_amb[df_amb["status"] == "Disponible"])
    total_amb = len(df_amb)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Solicitudes (últ. 24h)", total_24h)
    c2.metric("Promedio asignación (min)", "—" if avg_dispatch is None else f"{avg_dispatch:.1f}")
    c3.metric("P1 abiertas", open_p1)
    c4.metric("Ambulancias disponibles", f"{available}/{total_amb}")

    st.divider()

    left, right = st.columns([1.2, 1])

    with left:
        st.markdown("### Solicitudes por estado")
        status_counts = df_req["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        st.dataframe(status_counts, use_container_width=True, hide_index=True)

        st.markdown("### Últimas 15 solicitudes")
        show = df_req.sort_values("requested_at", ascending=False).head(15)[
            ["request_code", "requested_at", "priority", "service_type", "pickup_address", "destination_address", "status"]
        ]
        st.dataframe(show, use_container_width=True, hide_index=True)

    with right:
        st.markdown("### Ambulancias por estado")
        amb_counts = df_amb["status"].value_counts().reset_index()
        amb_counts.columns = ["status", "count"]
        st.dataframe(amb_counts, use_container_width=True, hide_index=True)

        st.markdown("### Tickets abiertos")
        df_t = query_df(conn, "SELECT * FROM tickets WHERE status IN ('Abierto','En proceso') ORDER BY created_at DESC LIMIT 10;")
        st.dataframe(df_t[["created_at", "priority", "category", "title", "status"]], use_container_width=True, hide_index=True)

# -------------------------
# Despacho
# -------------------------
elif module == "Despacho (Solicitudes)":
    st.subheader("Despacho (CAD) – Registro, asignación y trazabilidad")

    tab1, tab2 = st.tabs(["Registrar solicitud", "Ver / actualizar solicitudes"])

    with tab1:
        st.markdown("#### Nueva solicitud")
        colA, colB, colC = st.columns(3)

        with colA:
            priority = st.selectbox("Prioridad", ["P1", "P2", "P3"], index=0)
            service_type = st.selectbox("Tipo de servicio", ["Urgencia", "Traslado", "Interhospitalario", "Domiciliario"], index=0)
            requester_name = st.text_input("Solicitante (nombre)")
            requester_phone = st.text_input("Solicitante (teléfono)")

        with colB:
            pickup_address = st.text_input("Dirección de recogida *")
            pickup_ref = st.text_input("Referencia recogida")
            destination_address = st.text_input("Destino *")
            destination_ref = st.text_input("Referencia destino")

        with colC:
            notes = st.text_area("Notas clínicas/operativas (breve)", height=120)
            st.info("Tip: en entrevista, diga que este módulo reduce reprocesos y mejora tiempos de respuesta.")
            submit = st.button("Registrar solicitud", type="primary")

        if submit:
            if not pickup_address.strip() or not destination_address.strip():
                st.error("Dirección de recogida y destino son obligatorias.")
            else:
                now = datetime.now()
                request_code = f"REQ-{now.strftime('%Y%m%d')}-{int(now.timestamp())%100000:05d}"
                exec_sql(conn, """
                    INSERT INTO requests(
                        request_code, requested_at, priority, requester_name, requester_phone,
                        pickup_address, pickup_ref, destination_address, destination_ref,
                        service_type, notes, status
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                """, (request_code, now.isoformat(), priority, requester_name, requester_phone,
                      pickup_address, pickup_ref, destination_address, destination_ref,
                      service_type, notes, "Nuevo"))
                st.success(f"Solicitud registrada: {request_code}")

    with tab2:
        df_req = query_df(conn, """
            SELECT r.id, r.request_code, r.requested_at, r.priority, r.service_type, r.pickup_address,
                   r.destination_address, r.status,
                   a.code as ambulance_code,
                   c.name as crew_lead
            FROM requests r
            LEFT JOIN ambulances a ON r.ambulance_id = a.id
            LEFT JOIN crews c ON r.crew_lead_id = c.id
            ORDER BY r.requested_at DESC;
        """)

        st.dataframe(df_req, use_container_width=True, hide_index=True)

        st.markdown("#### Actualizar estado / asignación (rápido)")
        req_codes = df_req["request_code"].tolist()
        if not req_codes:
            st.info("No hay solicitudes para actualizar.")
        else:
            sel_code = st.selectbox("Seleccione solicitud", req_codes)
            sel_row = df_req[df_req["request_code"] == sel_code].iloc[0]

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                new_status = st.selectbox("Nuevo estado", ["Nuevo", "Asignado", "En camino", "En escena", "Trasladando", "Cerrado", "Cancelado"],
                                          index=["Nuevo", "Asignado", "En camino", "En escena", "Trasladando", "Cerrado", "Cancelado"].index(sel_row["status"]))
            with col2:
                df_amb = query_df(conn, "SELECT id, code, status FROM ambulances ORDER BY code;")
                amb_options = ["(Sin asignar)"] + [f"{r.code} [{r.status}]" for r in df_amb.itertuples()]
                amb_choice = st.selectbox("Ambulancia", amb_options, index=0)
            with col3:
                df_c = query_df(conn, "SELECT id, name, role FROM crews WHERE active=1 ORDER BY name;")
                crew_options = ["(Sin líder)"] + [f"{r.name} ({r.role})" for r in df_c.itertuples()]
                crew_choice = st.selectbox("Líder de tripulación", crew_options, index=0)
            with col4:
                action = st.button("Aplicar cambios", type="primary")

            if action:
                # parse ambulance
                ambulance_id = None
                if amb_choice != "(Sin asignar)":
                    amb_code = amb_choice.split(" [")[0]
                    ambulance_id = int(df_amb[df_amb["code"] == amb_code].iloc[0]["id"])

                crew_id = None
                if crew_choice != "(Sin líder)":
                    crew_name = crew_choice.split(" (")[0]
                    crew_id = int(df_c[df_c["name"] == crew_name].iloc[0]["id"])

                # timestamps by state
                now = datetime.now().isoformat()
                fields = {"status": new_status, "ambulance_id": ambulance_id, "crew_lead_id": crew_id}

                # business rule: set assigned_at if moving to Asignado and empty
                cur = conn.cursor()
                cur.execute("SELECT assigned_at FROM requests WHERE request_code=?", (sel_code,))
                prev_assigned = cur.fetchone()[0]

                assign_at = prev_assigned
                if new_status == "Asignado" and not prev_assigned:
                    assign_at = now

                # optional timestamps for other statuses
                ts_fields = {}
                if new_status == "En camino":
                    ts_fields["departed_at"] = now
                elif new_status == "En escena":
                    ts_fields["arrived_scene_at"] = now
                elif new_status == "Trasladando":
                    ts_fields["departed_scene_at"] = now
                elif new_status == "Cerrado":
                    ts_fields["arrived_destination_at"] = now
                    ts_fields["closed_at"] = now
                elif new_status == "Cancelado":
                    ts_fields["closed_at"] = now

                exec_sql(conn, """
                    UPDATE requests
                    SET status=?,
                        ambulance_id=?,
                        crew_lead_id=?,
                        assigned_at=COALESCE(assigned_at, ?),
                        departed_at=COALESCE(departed_at, ?),
                        arrived_scene_at=COALESCE(arrived_scene_at, ?),
                        departed_scene_at=COALESCE(departed_scene_at, ?),
                        arrived_destination_at=COALESCE(arrived_destination_at, ?),
                        closed_at=COALESCE(closed_at, ?)
                    WHERE request_code=?
                """, (
                    new_status,
                    ambulance_id,
                    crew_id,
                    assign_at,
                    ts_fields.get("departed_at"),
                    ts_fields.get("arrived_scene_at"),
                    ts_fields.get("departed_scene_at"),
                    ts_fields.get("arrived_destination_at"),
                    ts_fields.get("closed_at"),
                    sel_code
                ))
                st.success("Actualización aplicada.")

# -------------------------
# Flota
# -------------------------
elif module == "Flota (Ambulancias)":
    st.subheader("Flota – Ambulancias, disponibilidad y trazabilidad")

    tab1, tab2 = st.tabs(["Registrar ambulancia", "Ver / actualizar"])

    with tab1:
        col1, col2, col3 = st.columns(3)
        with col1:
            code = st.text_input("Código (ej: AP-TAB-01) *")
            amb_type = st.selectbox("Tipo", ["TAB", "TAM", "Medicalizada"])
        with col2:
            status = st.selectbox("Estado", ["Disponible", "En servicio", "Mantenimiento", "Fuera de servicio"])
            last_km = st.number_input("Kilometraje actual", min_value=0, value=0, step=100)
        with col3:
            notes = st.text_area("Notas", height=100)
            add = st.button("Registrar ambulancia", type="primary")

        if add:
            if not code.strip():
                st.error("El código es obligatorio.")
            else:
                try:
                    exec_sql(conn, """
                        INSERT INTO ambulances(code,type,status,last_km,notes,created_at)
                        VALUES(?,?,?,?,?,?)
                    """, (code.strip(), amb_type, status, int(last_km), notes, datetime.now().isoformat()))
                    st.success("Ambulancia registrada.")
                except sqlite3.IntegrityError:
                    st.error("Ese código ya existe.")

    with tab2:
        df_amb = query_df(conn, "SELECT * FROM ambulances ORDER BY code;")
        st.dataframe(df_amb, use_container_width=True, hide_index=True)

        st.markdown("#### Actualizar estado / km")
        if len(df_amb) > 0:
            sel = st.selectbox("Seleccionar ambulancia", df_amb["code"].tolist())
            row = df_amb[df_amb["code"] == sel].iloc[0]
            colA, colB, colC = st.columns(3)
            with colA:
                new_status = st.selectbox("Nuevo estado", ["Disponible", "En servicio", "Mantenimiento", "Fuera de servicio"],
                                          index=["Disponible", "En servicio", "Mantenimiento", "Fuera de servicio"].index(row["status"]))
            with colB:
                new_km = st.number_input("Nuevo kilometraje", min_value=0, value=int(row["last_km"]), step=100)
            with colC:
                new_notes = st.text_input("Nota corta", value=row["notes"] or "")
                upd = st.button("Actualizar", type="primary")

            if upd:
                exec_sql(conn, "UPDATE ambulances SET status=?, last_km=?, notes=? WHERE code=?",
                         (new_status, int(new_km), new_notes, sel))
                st.success("Actualizado.")
        else:
            st.info("No hay ambulancias registradas.")

# -------------------------
# Mantenimientos
# -------------------------
elif module == "Mantenimientos":
    st.subheader("Mantenimientos – preventivos/correctivos")

    df_amb = query_df(conn, "SELECT id, code, type, status, last_km FROM ambulances ORDER BY code;")
    if len(df_amb) == 0:
        st.info("Primero registre ambulancias.")
        st.stop()

    tab1, tab2 = st.tabs(["Programar mantenimiento", "Ver mantenimientos"])

    with tab1:
        amb_choice = st.selectbox("Ambulancia", [f"{r.code} ({r.type})" for r in df_amb.itertuples()])
        amb_code = amb_choice.split(" (")[0]
        amb_id = int(df_amb[df_amb["code"] == amb_code].iloc[0]["id"])

        col1, col2, col3 = st.columns(3)
        with col1:
            maint_type = st.selectbox("Tipo", ["Preventivo", "Correctivo"])
            status = st.selectbox("Estado", ["Programado", "En proceso", "Finalizado"])
        with col2:
            due_date = st.date_input("Fecha programada", value=datetime.now().date())
            km_due = st.number_input("KM objetivo (opcional)", min_value=0, value=0, step=500)
        with col3:
            cost = st.number_input("Costo COP (opcional)", min_value=0.0, value=0.0, step=10000.0)
            provider = st.text_input("Proveedor/Taller (opcional)")

        notes = st.text_area("Notas", height=100)
        if st.button("Guardar mantenimiento", type="primary"):
            exec_sql(conn, """
                INSERT INTO maintenance(ambulance_id,created_at,maint_type,due_date,km_due,status,cost_cop,provider,notes)
                VALUES(?,?,?,?,?,?,?,?,?)
            """, (amb_id, datetime.now().isoformat(), maint_type, due_date.isoformat(), int(km_due), status, float(cost), provider, notes))
            st.success("Mantenimiento guardado.")

    with tab2:
        df_m = query_df(conn, """
            SELECT m.id, a.code as ambulance, m.created_at, m.maint_type, m.due_date, m.km_due, m.status, m.cost_cop, m.provider, m.notes
            FROM maintenance m
            JOIN ambulances a ON m.ambulance_id = a.id
            ORDER BY m.created_at DESC;
        """)
        st.dataframe(df_m, use_container_width=True, hide_index=True)

# -------------------------
# Checklist prehospitalario
# -------------------------
elif module == "Checklist prehospitalario":
    st.subheader("Checklist / Registro prehospitalario básico (demo)")

    df_open = query_df(conn, """
        SELECT id, request_code, requested_at, priority, service_type, status
        FROM requests
        WHERE status IN ('Asignado','En camino','En escena','Trasladando','Nuevo')
        ORDER BY requested_at DESC;
    """)

    if len(df_open) == 0:
        st.info("No hay solicitudes abiertas para diligenciar checklist.")
        st.stop()

    sel = st.selectbox("Seleccione una solicitud abierta", df_open["request_code"].tolist())
    req_id = int(df_open[df_open["request_code"] == sel].iloc[0]["id"])

    st.caption("Esto es un registro mínimo para piloto. En producción debe alinearse a historia clínica y auditoría.")

    col1, col2, col3 = st.columns(3)
    with col1:
        patient_id = st.text_input("Identificación paciente (opcional)")
        age = st.number_input("Edad", min_value=0, value=0, step=1)
        sex = st.selectbox("Sexo", ["", "M", "F", "O"])
        chief = st.text_area("Motivo de consulta (breve)", height=80)
    with col2:
        hr = st.number_input("FC (lpm)", min_value=0, value=0, step=1)
        rr = st.number_input("FR (rpm)", min_value=0, value=0, step=1)
        spo2 = st.number_input("SpO2 (%)", min_value=0, value=0, step=1)
        ta = st.text_input("TA (ej: 120/80)")
        temp = st.number_input("Temp (°C)", min_value=0.0, value=0.0, step=0.1)
    with col3:
        interventions = st.text_area("Intervenciones (breve)", height=140)
        signed_by = st.text_input("Firmado por (nombre)")
        save = st.button("Guardar checklist", type="primary")

    if save:
        exec_sql(conn, """
            INSERT INTO checklists(
                request_id, created_at, patient_id, patient_age, sex, chief_complaint,
                vitals_hr, vitals_rr, vitals_spo2, vitals_ta, vitals_temp,
                interventions, signed_by
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (req_id, datetime.now().isoformat(), patient_id, int(age), sex or None, chief,
              int(hr) or None, int(rr) or None, int(spo2) or None, ta, float(temp) or None,
              interventions, signed_by))
        st.success("Checklist guardado.")

    st.divider()
    df_c = query_df(conn, """
        SELECT created_at, patient_id, patient_age, sex, chief_complaint, vitals_hr, vitals_rr, vitals_spo2, vitals_ta, vitals_temp, interventions, signed_by
        FROM checklists
        WHERE request_id=?
        ORDER BY created_at DESC;
    """, (req_id,))
    st.markdown("#### Historial de checklists de esta solicitud")
    st.dataframe(df_c, use_container_width=True, hide_index=True)

# -------------------------
# Tickets / Mesa de ayuda
# -------------------------
elif module == "Mesa de ayuda (Tickets)":
    st.subheader("Mesa de ayuda – Tickets P1/P2/P3 (TI/Operación)")

    tab1, tab2 = st.tabs(["Crear ticket", "Ver / actualizar"])

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            category = st.selectbox("Categoría", ["TI", "Despacho", "Flota", "Usuarios", "Reportes"])
            priority = st.selectbox("Prioridad", ["P1", "P2", "P3"], index=1)
            title = st.text_input("Título *")
        with col2:
            owner = st.text_input("Responsable (opcional)")
            desc = st.text_area("Descripción", height=120)

        if st.button("Crear ticket", type="primary"):
            if not title.strip():
                st.error("El título es obligatorio.")
            else:
                exec_sql(conn, """
                    INSERT INTO tickets(created_at, category, priority, title, description, status, owner)
                    VALUES(?,?,?,?,?,?,?)
                """, (datetime.now().isoformat(), category, priority, title.strip(), desc, "Abierto", owner))
                st.success("Ticket creado.")

    with tab2:
        df_t = query_df(conn, "SELECT * FROM tickets ORDER BY created_at DESC;")
        st.dataframe(df_t[["id", "created_at", "priority", "category", "title", "status", "owner"]], use_container_width=True, hide_index=True)

        if len(df_t) > 0:
            tid = st.selectbox("Seleccionar ticket (ID)", df_t["id"].tolist())
            row = df_t[df_t["id"] == tid].iloc[0]
            colA, colB, colC = st.columns(3)
            with colA:
                new_status = st.selectbox("Estado", ["Abierto", "En proceso", "Resuelto", "Cerrado"],
                                          index=["Abierto", "En proceso", "Resuelto", "Cerrado"].index(row["status"]))
            with colB:
                new_owner = st.text_input("Responsable", value=row["owner"] or "")
            with colC:
                close = st.button("Actualizar ticket", type="primary")

            if close:
                closed_at = datetime.now().isoformat() if new_status in ["Resuelto", "Cerrado"] else None
                exec_sql(conn, "UPDATE tickets SET status=?, owner=?, closed_at=? WHERE id=?",
                         (new_status, new_owner, closed_at, int(tid)))
                st.success("Ticket actualizado.")

# -------------------------
# Configuración / Demo
# -------------------------
elif module == "Configuración / Demo":
    st.subheader("Configuración y demostración")

    st.markdown("### ¿Cómo lo presentas en la entrevista?")
    st.write(
        "1) **Esto no es solo ‘un software’**: es un **sistema de control operativo** para reducir tiempos de respuesta y evitar reprocesos.\n"
        "2) En 90 días puedes tenerlo en piloto con 1 ambulancia + despacho.\n"
        "3) Luego se evoluciona: roles, auditoría, interoperabilidad, reportes RIPS, hosting y seguridad."
    )

    st.markdown("### Botón: reset demo (borra DB local)")
    if st.button("Reiniciar base de datos demo", type="secondary"):
        conn.close()
        import os
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        st.success("DB eliminada. Recarga la página para regenerar demo.")
        st.stop()

    st.markdown("### Export rápido (CSV) para reportes")
    df_req = query_df(conn, "SELECT * FROM requests ORDER BY requested_at DESC;")
    st.download_button("Descargar solicitudes (CSV)", df_req.to_csv(index=False).encode("utf-8"),
                       file_name="solicitudes.csv", mime="text/csv")

    df_amb = query_df(conn, "SELECT * FROM ambulances ORDER BY code;")
    st.download_button("Descargar ambulancias (CSV)", df_amb.to_csv(index=False).encode("utf-8"),
                       file_name="ambulancias.csv", mime="text/csv")

    df_t = query_df(conn, "SELECT * FROM tickets ORDER BY created_at DESC;")
    st.download_button("Descargar tickets (CSV)", df_t.to_csv(index=False).encode("utf-8"),
                       file_name="tickets.csv", mime="text/csv")

st.caption("MVP académico/demostrativo. Para producción: control de roles, cifrado, auditoría, backups, y migración a Postgres + hosting.")