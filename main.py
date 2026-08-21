def init_db():
    # نستخدم مساراً ثابتاً في المجلد الحالي
    conn = sqlite3.connect("guild_game.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            job TEXT,
            hp INTEGER,
            gold INTEGER DEFAULT 500
        )
    ''')
    conn.commit()
    conn.close()

def register_player(user_id, username, chosen_job):
    conn = sqlite3.connect("guild_game.db")
    cursor = conn.cursor()
    
    # التحقق المباشر
    cursor.execute("SELECT user_id FROM players WHERE user_id = ?", (user_id,))
    if cursor.fetchone():
        conn.close()
        return "⚠️ أنت مسجل بالفعل مسبقاً! لا يمكنك التسجيل مرة أخرى."

    # إذا لم يكن مسجلاً، نسجله
    cursor.execute("INSERT INTO players (user_id, username, job) VALUES (?, ?, ?)", (user_id, username, chosen_job))
    conn.commit()
    conn.close()
    return f"🎉 مبروك يا {username}! تم تسجيلك بنجاح في مهنة {chosen_job}."
