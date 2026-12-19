package io.github.zzeehhqo59.speaker

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.IBinder
import java.io.ByteArrayOutputStream
import java.io.EOFException
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.concurrent.atomic.AtomicInteger
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread
import kotlin.math.max

class StreamService : Service() {
    companion object {
        const val ACTION_CONNECT = "io.github.zzeehhqo59.speaker.CONNECT"
        const val ACTION_STOP = "io.github.zzeehhqo59.speaker.STOP"
        const val ACTION_VOLUME = "io.github.zzeehhqo59.speaker.VOLUME"
        const val ACTION_STATUS = "io.github.zzeehhqo59.speaker.STATUS"
        const val EXTRA_IP = "ip"
        const val EXTRA_PIN = "pin"
        const val EXTRA_ID = "device_id"
        const val EXTRA_VOLUME = "volume"
        const val EXTRA_MESSAGE = "message"
        const val EXTRA_CONNECTED = "connected"
        private const val PORT = 48750
        private const val CHANNEL = "speaker_playback"
        @Volatile var isConnected = false
            private set
        @Volatile var isConnecting = false
            private set
        @Volatile var lastStatus = "พร้อมเชื่อมต่อ"
            private set
    }
    @Volatile private var socket: Socket? = null
    @Volatile private var output: AudioTrack? = null
    @Volatile private var gain = 0.85f
    private val generation = AtomicInteger()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL, "เสียงจากคอมพิวเตอร์", NotificationManager.IMPORTANCE_LOW))
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when(intent?.action) {
            ACTION_CONNECT -> {
                startForeground(401, Notification.Builder(this, CHANNEL)
                    .setSmallIcon(android.R.drawable.ic_media_play)
                    .setContentTitle("Speaker")
                    .setContentText("กำลังเชื่อมต่อเสียงจาก Windows")
                    .setOngoing(true).build())
                startReceiver(
                    intent.getStringExtra(EXTRA_IP).orEmpty(),
                    intent.getStringExtra(EXTRA_PIN).orEmpty(),
                    intent.getStringExtra(EXTRA_ID).orEmpty()
                )
            }
            ACTION_STOP -> {
                generation.incrementAndGet()
                socket?.close()
                output?.pause()
                updateStatus("ตัดการเชื่อมต่อแล้ว", false)
                stopSelf()
            }
            ACTION_VOLUME -> {
                gain = intent.getFloatExtra(EXTRA_VOLUME,gain).coerceIn(0f,1f)
                output?.setVolume(gain)
            }
        }
        return START_NOT_STICKY
    }

    private fun startReceiver(host: String, pin: String, deviceId: String) {
        val id = generation.incrementAndGet()
        socket?.close()
        updateStatus("กำลังเชื่อมต่อ...",false,true)
        thread(name="SpeakerAudio",isDaemon=true) {
            var current: Socket? = null
            var track: AudioTrack? = null
            try {
                require(host.isNotBlank()) { "ยังไม่พบ IP ของคอมพิวเตอร์" }
                val prefs = getSharedPreferences("connection", MODE_PRIVATE)
                val storedId = prefs.getString("device_id","").orEmpty()
                val storedKey = prefs.getString("device_key","").orEmpty()
                val trusted = deviceId.length == 32 && deviceId == storedId && storedKey.length == 64
                require(trusted || pin.matches(Regex("\\d{6}"))) {
                    "จับคู่ครั้งแรกด้วย PIN 6 หลักก่อนค่ะ"
                }
                current = Socket()
                socket = current
                current.tcpNoDelay = true
                current.connect(InetSocketAddress(host,PORT),4000)
                current.soTimeout = 8000
                val input = current.getInputStream()
                val outputStream = current.getOutputStream()
                if (trusted) {
                    val nonce = ByteArray(16)
                    SecureRandom().nextBytes(nonce)
                    val nonceHex = nonce.toHex()
                    val mac = Mac.getInstance("HmacSHA256")
                    mac.init(SecretKeySpec(storedKey.hexBytes(),"HmacSHA256"))
                    val proof = mac.doFinal(nonce).toHex()
                    outputStream.write(("PSPK/2 AUTH $nonceHex $proof\n").toByteArray(Charsets.US_ASCII))
                } else {
                    outputStream.write(("PSPK/2 PAIR $pin\n").toByteArray(Charsets.US_ASCII))
                }
                outputStream.flush()
                val response = readLine(input)
                if (response == "ERR AUTH") error("PIN หรือข้อมูลจับคู่ไม่ถูกต้อง")
                if (trusted) {
                    check(response == "OK 48000 2 16") { "รูปแบบเสียงไม่รองรับ" }
                } else {
                    check(response.startsWith("OK TOKEN ")) { "จับคู่คอมไม่สำเร็จ" }
                    val key = response.removePrefix("OK TOKEN ")
                    check(deviceId.length == 32 && key.matches(Regex("[0-9a-f]{64}"))) {
                        "ข้อมูลจับคู่ไม่สมบูรณ์"
                    }
                    prefs.edit().putString("device_id",deviceId)
                        .putString("device_key",key).putString("host",host).apply()
                }
                if (id != generation.get()) return@thread
                val minBuffer = AudioTrack.getMinBufferSize(
                    48000,AudioFormat.CHANNEL_OUT_STEREO,AudioFormat.ENCODING_PCM_16BIT)
                check(minBuffer > 0) { "มือถือไม่รองรับเสียง PCM" }
                track = AudioTrack.Builder()
                    .setAudioAttributes(AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                    .setAudioFormat(AudioFormat.Builder()
                        .setSampleRate(48000)
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build())
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .setBufferSizeInBytes(max(minBuffer * 2, 38400)).build()
                check(track.state == AudioTrack.STATE_INITIALIZED) { "เปิดระบบเสียงไม่สำเร็จ" }
                this.output = track
                track.setVolume(gain)
                track.play()
                updateStatus("เชื่อมต่อแล้ว • เสียงกำลังเล่นบนมือถือ",true)
                val pcm = ByteArray(3840)
                while (id == generation.get()) {
                    var filled = 0
                    while (filled < pcm.size) {
                        val n = input.read(pcm,filled,pcm.size-filled)
                        if (n < 0) throw EOFException("คอมพิวเตอร์หยุดส่งเสียง")
                        filled += n
                    }
                    var used = 0
                    while (used < pcm.size) {
                        val n = track.write(pcm,used,pcm.size-used,AudioTrack.WRITE_BLOCKING)
                        if (n <= 0) error("เล่นเสียงผิดพลาด: $n")
                        used += n
                    }
                }
            } catch (ex: Exception) {
                if (id == generation.get()) {
                    val message = when(ex) {
                        is SocketTimeoutException -> "หมดเวลาเชื่อมต่อ • ตรวจสอบ USB/Wi-Fi"
                        is java.net.ConnectException -> "คอมไม่ตอบกลับ • ตรวจสอบ Firewall"
                        else -> ex.message ?: "รับเสียงไม่สำเร็จ"
                    }
                    updateStatus(message,false)
                }
            } finally {
                try { track?.pause();track?.flush();track?.release() } catch(_:Exception) {}
                try { current?.close() } catch(_:Exception) {}
                if (id == generation.get()) {
                    socket = null
                    output = null
                    stopSelf()
                }
            }
        }
    }

    private fun readLine(input: java.io.InputStream): String {
        val stream = ByteArrayOutputStream()
        while (stream.size() < 160) {
            val c = input.read()
            if(c < 0) throw EOFException("คอมตัดการเชื่อมต่อ")
            if(c == 10) return stream.toString("US-ASCII")
            stream.write(c)
        }
        error("การตอบกลับยาวผิดปกติ")
    }

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it.toInt() and 0xff) }

    private fun String.hexBytes(): ByteArray =
        chunked(2).map { it.toInt(16).toByte() }.toByteArray()

    private fun updateStatus(message:String, connected:Boolean, connecting:Boolean=false) {
        isConnected = connected
        isConnecting = connecting
        lastStatus = message
        sendBroadcast(Intent(ACTION_STATUS).apply {
            setPackage(packageName)
            putExtra(EXTRA_MESSAGE,message)
            putExtra(EXTRA_CONNECTED,connected)
        })
    }

    override fun onDestroy() {
        generation.incrementAndGet()
        socket?.close()
        super.onDestroy()
    }
}
