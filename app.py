import streamlit as st
from datetime import datetime, time as _time
from pawpal_system import Task, Pet, Owner, Scheduler
from nl_parser import parse_task_nl

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")
st.title("🐾 PawPal+")


# --- Session state init ---
if "owner" not in st.session_state:
    st.session_state.owner = None
if "pet" not in st.session_state:
    st.session_state.pet = None
if "parsed_task" not in st.session_state:
    st.session_state.parsed_task = None


# --- Owner & Pet setup ---
st.subheader("Owner & Pet")
col1, col2, col3 = st.columns(3)
with col1:
    owner_name = st.text_input("Owner name")
with col2:
    pet_name = st.text_input("Pet name")
with col3:
    species = st.selectbox("Species", ["dog", "cat", "other"], index=1)

if st.button("Add pet"):
    if owner_name and pet_name:
        owner = Owner(owner_name)
        pet = Pet(pet_name, species)
        owner.add_pet(pet)
        st.session_state.owner = owner
        st.session_state.pet = pet
        st.success(f"Added {pet_name} for {owner_name}!")
    else:
        st.error("Name fields cannot be empty.")

if st.session_state.owner:
    st.caption(f"Owner: {st.session_state.owner.name} | Pet: {st.session_state.pet.name}")

st.divider()


# --- Task input ---
st.subheader("Tasks")

col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    task_title = st.text_input("Task title", value="Morning walk")
with col2:
    duration = st.number_input("Duration (min)", min_value=1, max_value=240, value=20)
with col3:
    priority = st.selectbox("Priority", ["low", "medium", "high"], index=2)
with col4:
    frequency = st.selectbox("Frequency", ["daily", "weekly"], index=0)
with col5:
    _time_options = ["No preference"] + [
        f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"
        for h in range(24) for m in [0, 30]
    ]
    preferred_time_str = st.selectbox("Preferred time", _time_options)

if st.button("Add task"):
    # Note: since pet will only be added if both owners and pet name fields aren't empty -> ensures owner is also initialized
    if st.session_state.pet is None:
        st.error("Add a pet first.")
    else:
        preferred_dt = (
            datetime.combine(datetime.today(), datetime.strptime(preferred_time_str, "%I:%M %p").time())
            if preferred_time_str != "No preference" else None
        )
        task = Task(title=task_title, duration=duration, priority=priority, frequency=frequency, preferred_time=preferred_dt)
        
        st.session_state.pet.add_task(task)
        st.success(f"Added: {task_title}")

# --- Natural language task creation ---
st.subheader("Natural Language Task Creation")

nl_input = st.text_area(
    "Describe a task in plain English",
    placeholder='e.g. "remind me to give Bella her flea medicine every 3 weeks at 9am"',
    height=80,
)

if st.button("Parse with AI"):
    if st.session_state.pet is None:
        st.error("Add a pet first.")
    elif not nl_input.strip():
        st.warning("Enter a task description.")
    else:
        with st.spinner("Parsing with AI — this may take a moment on first use..."):
            try:
                parsed = parse_task_nl(
                    nl_input.strip(),
                    owner_name=st.session_state.owner.name,
                    pet_name=st.session_state.pet.name,
                )
                if parsed:
                    st.session_state.parsed_task = parsed
                else:
                    st.error("Could not parse task. Try rephrasing.")
            except Exception as e:
                st.error(f"API error: {e}")

if st.session_state.parsed_task:
    p = st.session_state.parsed_task

    freq_label = p["frequency"]
    if p["frequency"] == "custom" and p.get("interval_days"):
        freq_label = f"every {p['interval_days']} days"

    time_label = "no preference"
    if p.get("preferred_hour") is not None:
        h, m = p["preferred_hour"], p.get("preferred_minute", 0)
        time_label = f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"

    st.info(
        f"**{p['title']}** · {p['duration']} min · {p['priority']} priority · "
        f"{freq_label} · {time_label}"
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Add parsed task"):
            preferred_dt = None
            if p.get("preferred_hour") is not None:
                preferred_dt = datetime.combine(
                    datetime.today(),
                    _time(p["preferred_hour"], p.get("preferred_minute", 0)),
                )
            frequency = p["frequency"] if p["frequency"] in ["daily", "weekly", "custom"] else "daily"
            task = Task(
                title=p["title"],
                duration=p["duration"],
                priority=p["priority"],
                frequency=frequency,
                preferred_time=preferred_dt,
                interval_days=p.get("interval_days"),
            )
            st.session_state.pet.add_task(task)
            st.session_state.parsed_task = None
            st.success(f"Added: {p['title']}")
    with col2:
        if st.button("Discard"):
            st.session_state.parsed_task = None

if st.session_state.pet:
    existing_tasks = st.session_state.pet.get_tasks()
    if existing_tasks:
        task_rows = [
            {
                "Title": t.title,
                "Duration (min)": t.duration,
                "Priority": t.priority,
                "Frequency": t.frequency,
                "Preferred Time": Task.format_time(t.preferred_time) if t.preferred_time else "—",
            }
            for t in existing_tasks
        ]
        st.table(task_rows)
    else:
        st.info("No tasks yet. Add one above.")

st.divider()

# --- Weekly schedule ---
st.subheader("Weekly Schedule")

if st.button("Generate schedule"):
    if st.session_state.owner is None:
        st.error("Add an owner and pet first.")
    elif not st.session_state.pet.get_tasks():
        st.warning("No tasks to schedule.")
    else:
        scheduler = Scheduler(st.session_state.owner)
        scheduler.generate_plan()

        for day, day_tasks in scheduler.schedule.items():
            st.markdown(f"**{day.strftime('%A, %b %d')}**")
            if not day_tasks:
                st.caption("No tasks scheduled.")
                continue

            rows = []
            for i, task in enumerate(day_tasks):
                end_dt = task.get_end_time()
                # start_str = task.scheduled_time
                # end_str = end_dt

                start_str = Task.format_time(task.scheduled_time) if task.scheduled_time else "—"
                end_str = Task.format_time(end_dt) if end_dt else "—"

                # check if this task conflicts with any earlier task on this day
                has_conflict = scheduler.has_conflict(day_tasks[:i], task)
                conflict_flag = "⚠️ Conflict" if has_conflict else ""

                rows.append({
                    "Title": task.title,
                    "Priority": task.priority,
                    "Start": start_str,
                    "End": end_str,
                    "Duration (min)": task.duration,
                    "": conflict_flag,
                })

            if any(r[""] for r in rows):
                st.warning("One or more tasks have scheduling conflicts on this day.")
            else:
                st.success(f"{len(rows)} task(s) scheduled successfully.")

            st.table(rows)