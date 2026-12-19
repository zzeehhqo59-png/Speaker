# Speaker — ใช้มือถือ Android เป็นลำโพงคอมพิวเตอร์

เวอร์ชัน **0.2.0 (ต้นแบบ)** — ส่งเสียงที่ Windows กำลังเล่นอยู่ไปออกลำโพงมือถือผ่าน **USB Tethering** หรือ **Wi-Fi ส่วนตัว** โดยไม่ต้อง Root ไม่ต้องเปิด USB Debugging

## ดาวน์โหลดไฟล์ติดตั้ง

เข้าแท็บ [Actions](../../actions/workflows/build.yml) → เลือกรายการ Build ล่าสุดที่ผ่านทั้งหมด → เลื่อนลงไป **Artifacts**

- **speaker-android-apk**: แตก ZIP แล้วติดตั้งไฟล์ \`app-debug.apk\` บนมือถือ Android 8.0 ขึ้นไป
- **speaker-windows-exe**: แตก ZIP แล้วเปิด \`Speaker-Windows.exe\` บน Windows 10/11

ไฟล์ถูกสร้างโดย GitHub Actions และอาจไม่มีให้ดาวน์โหลดจนกว่า Build จะสำเร็จ APK เป็น debug build สำหรับทดลอง ไม่ใช่ release ที่เซ็นสำหรับเผยแพร่

## วิธีเชื่อมต่อผ่านสาย USB

1. เปิด \`Speaker-Windows.exe\` บนคอมพิวเตอร์ (ถ้า Windows Firewall ถาม ให้ยอมรับเฉพาะ Private Network ที่เชื่อถือ)
2. เสียบสาย USB ที่ส่งข้อมูลได้เข้ามือถือ
3. เปิดเมนู **USB Tethering / แชร์อินเทอร์เน็ตผ่าน USB** ในการตั้งค่า Android การเชื่อมต่อนี้ใช้เครือข่ายผ่านสาย ไม่ใช่ USB Audio Class
4. หาก IP ของอะแดปเตอร์ USB ไม่ขึ้นที่หน้าต่างคอม ให้ปิดแล้วเปิด EXE ใหม่
5. เปิดแอป Speaker บนมือถือ กรอก **IP ของคอมฝั่ง USB** และ **PIN 6 หลัก** จากหน้าต่าง EXE
6. กดเชื่อมต่อ แล้วเล่นเพลงหรือวิดีโอใน Windows

วิธี Wi-Fi: คอมและมือถืออยู่ในเครือข่ายส่วนตัวเดียวกัน แล้วใช้ IP LAN ของคอมแทน USB

## คำเตือนและข้อจำกัด

- ตอนนี้ยัง **ไม่รองรับ Bluetooth** 
- สัญญาณเสียงยัง **ไม่มีการเข้ารหัส**; ห้ามใช้กับ Wi-Fi สาธารณะหรือเครือข่ายที่ไม่ไว้ใจ
- การแชร์อินเทอร์เน็ตผ่าน USB อาจใช้ดาต้ามือถือบนคอมโดยไม่ตั้งใจ
- เสียงอาจดังทั้งจากลำโพงคอมและมือถือเพราะจับเสียงด้วย Windows WASAPI loopback
- ความหน่วงและความเข้ากันได้กับไดรเวอร์แต่ละเครื่องยังต้องทดสอบจริง
- **ผ่าน Build ไม่ได้แปลว่าทดสอบเสียงจริงระหว่างคอมกับมือถือผ่านแล้ว**

## สำหรับนักพัฒนา

- Android: Kotlin / Jetpack Compose / foreground media playback service / AudioTrack
- Windows: Python, SoundCard (WASAPI loopback), NumPy, psutil; สร้าง EXE ด้วย PyInstaller
- Transport: TCP port 48750, PIN 6 หลักเปลี่ยนทุกครั้งที่เปิดโปรแกรม, 48 kHz stereo PCM16
- Android build: \`./gradlew assembleDebug\`
- ทดสอบ protocol: \`python -m unittest discover -s desktop/tests -v\`
- ถ้าไม่ใช้ EXE: ติดตั้ง Python 3 แล้วเปิด \`desktop/start_windows.bat\`
- เสียงทดสอบ: \`Speaker-Windows.exe --test-tone\` ใน Command Prompt

รหัสแอปเดิม \`io.github.zzeehhqo59.speaker\` ถูกเก็บไว้ เพื่อให้สามารถอัปเดตทับแอป Speaker เดิมได้
