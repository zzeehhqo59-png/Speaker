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
import java.util.concurrent.atomic.AtomicInteger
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
    @Volatile private var volume = 0.85f
    private val generation = AtomicInteger()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL, "เสียงจากคอมพิวเตอร์", NotificationManager.IMPORTANCE_LOW))
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_CONNECT -> {
                startForeground(401, Notification.Builder(this, CHANNEL)
                    .setSmallIcon(android.R.drawable.ic_media_play)
                    .setContentTitle("Speaker")
                    .setContentText("กำลังรับเสียงจาก Windows")
                    .setOngoing(true).build())
                startReceiver(intent.getStringExtra(EXTRA_IP).orEmpty(),
                    intent.getStringExtra(EXTRA_PIN).orEmpty())
            }
            ACTION_STOP -> {
                generation.incrementAndGet()
                closeSocket()
                output?.pause()
                updateStatus("หยุดเชื่อมต่อแล้ว", false)
                stopSelf()
            }
            ACTION_VOLUME -> {
                volume = intent.getFloatExtra(EXTRA_VOLUME, volume).coerceIn(0f, 1f)
                output?.setVolume(volume)
            }
        }
        return START_NOT_STICKY
    }

    private fun startReceiver(host: String, pin: String) {
        val id = generation.incrementAndGet()
        closeSocket()
        updateStatus("กำลังเชื่อมต่อ...", false, true)
        thread(name = "SpeakerAudio", isDaemon = true) {
            var currentSocket: Socket? = null
            var player: AudioTrack? = null
            try {
                require(host.isNotBlank() && pin.length == 6 && pin.all(Char::isDigit)) {
                    "IP หรือ PIN ไม่ถูกต้อง"
                }
                currentSocket = Socket()
                socket = currentSocket
                currentSocket.tcpNoDelay = true
                currentSocket.connect(InetSocketAddress(host, PORT), 5000)
                currentSocket.soTimeout = 6000
                val input = currentSocket.getInputStream()
                currentSocket.getOutputStream().apply {
                    write(("PSPK/1 " + pin + "\n").toByteArray(Charsets.US_ASCII))
                    flush()
                }
                val header = readLine(input)
                if (header == "ERR AUTH") error("PIN ไม่ถูกต้อง")
                check(header == "OK 48000 2 16") { "รูปแบบเสียงไม่รองรับ" }
                if (id != generation.get()) return@thread

                val minSize = AudioTrack.getMinBufferSize(
                    48000, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT)
                check(minSize > 0) { "อุปกรณ์ไม่รองรับเสียง PCM" }
                player = AudioTrack.Builder()
                    .setAudioAttributes(AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                    .setAudioFormat(AudioFormat.Builder()
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(48000)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build())
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .setBufferSizeInBytes(max(minSize * 2, 38400)).build()
                check(player.state == AudioTrack.STATE_INITIALIZED) { "เปิดเสียงไม่สำเร็จ" }
                output = player
                player.setVolume(volume)
                player.play()
                updateStatus("เชื่อมต่อแล้ว • 48 kHz Stereo", true)
                val pcm = ByteArray(3840)
                while (id == generation.get()) {
                    var count = 0
                    while (count < pcm.size) {
                        val n = input.read(pcm, count, pcm.size - count)
                        if (n < 0) throw EOFException("คอมหยุดส่งเสียง")
                        count += n
                    }
                    var written = 0
                    while (written < pcm.size) {
                        val n = player.write(pcm, written, pcm.size - written, AudioTrack.WRITE_BLOCKING)
                        if (n <= 0) error("ระบบเสียงขัดข้อง: " + n)
                        written += n
                    }
                }
            } catch (ex: Exception) {
                if (id == generation.get()) {
                    val message = when (ex) {
                        is SocketTimeoutException -> "การเชื่อมต่อหมดเวลา ตรวจสอบ IP"
                        is java.net.ConnectException -> "ติดต่อคอมไม่ได้ ตรวจสอบ Firewall"
                        else -> ex.message ?: "รับเสียงไม่สำเร็จ"
                    }
                    updateStatus(message, false)
                }
            } finally {
                try { player?.pause(); player?.flush(); player?.release() } catch (_: Exception) {}
                try { currentSocket?.close() } catch (_: Exception) {}
                if (id == generation.get()) {
                    output = null
                    socket = null
                    stopSelf()
                }
            }
        }
    }

    private fun readLine(input: java.io.InputStream): String {
        val bytes = ByteArrayOutputStream()
        while (bytes.size() < 80) {
            val c = input.read()
            if (c < 0) throw EOFException("คอมตัดการเชื่อมต่อ")
            if (c == 10) return bytes.toString("US-ASCII")
            bytes.write(c)
        }
        error("ข้อมูลจับคู่ยาวผิดปกติ")
    }

    private fun closeSocket() {
        try { socket?.close() } catch (_: Exception) {}
        socket = null
    }

    private fun updateStatus(message: String, connected: Boolean, connecting: Boolean = false) {
        isConnected = connected
        isConnecting = connecting
        lastStatus = message
        sendBroadcast(Intent(ACTION_STATUS).apply {
            setPackage(packageName)
            putExtra(EXTRA_MESSAGE, message)
            putExtra(EXTRA_CONNECTED, connected)
        })
    }

    override fun onDestroy() {
        generation.incrementAndGet()
        closeSocket()
        super.onDestroy()
    }
}
