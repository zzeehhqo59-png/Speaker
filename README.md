# Speaker — โทรศัพท์ Android เป็นลำโพงคอม Windows

## เวอร์ชัน 0.3.0 (ต้นแบบทดสอบ)

**สิ่งที่เพิ่ม:** แอป Windows มีหน้าต่างปกติแทน CMD; มือถือค้นหา Windows ผ่านเครือข่าย USB Tethering หรือ Wi-Fi โดยอัตโนมัติ; จับคู่ด้วย PIN **ครั้งแรกเท่านั้น** จากนั้นจดจำคอมและเชื่อมต่อใหม่เมื่อเปิดแอป

### ดาวน์โหลด
ดู GitHub **Actions** และเลือกงานที่ Build ผ่านของ commit ล่าสุด
- **speaker-android-apk**: แตก ZIP และติดตั้ง `app-debug.apk` (Android 8.0+)
- **speaker-windows-portable**: แตก ZIP ทั้งหมด แล้วดับเบิลคลิก `Speaker-Portable/START_SPEAKER.cmd` เพื่อเปิด **หน้าต่าง GUI** โดยไม่ติดตั้ง Python

**ต้องอัปเดตทั้งสองฝั่งเป็นเวอร์ชัน 0.3** เพราะโปรโตคอลจับคู่เปลี่ยนแล้ว โปรแกรม 0.2 ใช้คู่กับ 0.3 ไม่ได้

### วิธีใช้ USB
1. เปิด Speaker Windows GUI
2. เสียบสาย USB เชื่อมมือถือกับคอม และเปิด **USB Tethering** จากการตั้งค่ามือถือ (ต้องทำเอง Android ไม่อนุญาตให้แอปทั่วไปเปิดให้)
3. เปิด Speaker Android → ระบบค้นหาคอมผ่านเครือข่าย USB โดยอัตโนมัติ หรือแตะ **ค้นหาคอมพิวเตอร์**
4. ครั้งแรกเท่านั้น กรอก PIN 6 หลักที่โชว์บน Windows แล้วแตะ **จับคู่และเชื่อมต่อ**
5. ครั้งถัดไป หากระบบเห็นคอมเครื่องเดิมที่เคยจับคู่ จะพยายามเชื่อมต่อให้อัตโนมัติระหว่างที่หน้าแอปเปิดอยู่

### Wi-Fi
ใช้งานได้เมื่อคอมและมือถืออยู่ใน LAN ส่วนตัวเดียวกันและเครือข่ายรองรับ UDP broadcast. Windows Firewall อาจต้องอนุญาต TCP **48750** และ UDP **48751** บน Private Networks

### ข้อจำกัดสำคัญ
- Bluetooth ยังไม่รองรับ และ **USB Tethering ต้องเปิดผ่าน Settings เอง** ไม่ใช่ USB Audio Class
- ไม่ได้เปิดแอปอัตโนมัติทันทีที่เสียบ USB; การค้นหาอัตโนมัติทำงานเมื่อเปิดหน้า Android Speaker
- เครือข่ายบางชนิดบล็อก UDP broadcast / Firewall; ถ้าหาไม่พบให้ตรวจค่า USB Tethering และ Windows Firewall
- โปรโตคอลเสียงส่ง PCM **ไม่เข้ารหัส**; ใช้เฉพาะ LAN ที่เชื่อถือ
- Windows อาจส่งเสียงออกทางลำโพงคอมไปพร้อมกัน และ USB Tethering อาจใช้ดาต้ามือถือ
- ยังไม่มีการทดสอบเสียงจริงบนอุปกรณ์ของผู้ใช้ GitHub Build สำเร็จไม่ได้รับประกันฮาร์ดแวร์ทุกรุ่น
- ฝั่ง Windows เก็บ pairing key ไว้ใน `%LOCALAPPDATA%\Speaker\pairing.json`, ฝั่ง Android เก็บใน private app preferences. หากข้อมูลถูกลบจะต้องจับคู่ใหม่

### สำหรับนักพัฒนา
- Android Kotlin, Jetpack Compose, foreground service, AudioTrack PCM16 stereo 48k
- Windows Python, Tkinter GUI, SoundCard WASAPI loopback, bundled embedded CPython
- UDP Discovery/1 port 48751; TCP PSPK/2 port 48750
- จับคู่ครั้งแรก PIN สร้าง token 256-bit สำหรับเครื่องที่เคยจับคู่ แล้วใช้ HMAC-SHA256 nonce สำหรับการเชื่อมต่อครั้งถัดไป
- Protocol tests: `python -m unittest discover -s desktop/tests -v`
- Android: `./gradlew assembleDebug`

App ID ยังคงเป็น `io.github.zzeehhqo59.speaker` และ versionCode เพิ่มเป็น 3
