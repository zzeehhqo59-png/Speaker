package io.github.zzeehhqo59.speaker

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val background = Color(0xFF101827)
private val surface = Color(0xFF1B2A3D)
private val highlight = Color(0xFF75E2C0)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        }
        val prefs = getSharedPreferences("connection", MODE_PRIVATE)
        setContent {
            var host by remember { mutableStateOf(prefs.getString("host", "") ?: "") }
            var pin by remember { mutableStateOf("") }
            var gain by remember { mutableFloatStateOf(0.85f) }
            var status by remember { mutableStateOf(StreamService.lastStatus) }
            var connected by remember { mutableStateOf(StreamService.isConnected) }
            var connecting by remember { mutableStateOf(StreamService.isConnecting) }

            DisposableEffect(Unit) {
                val receiver = object : BroadcastReceiver() {
                    override fun onReceive(context: Context?, intent: Intent?) {
                        status = intent?.getStringExtra(StreamService.EXTRA_MESSAGE) ?: return
                        connected = intent.getBooleanExtra(StreamService.EXTRA_CONNECTED, false)
                        connecting = StreamService.isConnecting
                    }
                }
                val filter = IntentFilter(StreamService.ACTION_STATUS)
                if (Build.VERSION.SDK_INT >= 33) {
                    registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED)
                } else {
                    @Suppress("DEPRECATION")
                    registerReceiver(receiver, filter)
                }
                onDispose { unregisterReceiver(receiver) }
            }

            MaterialTheme(colorScheme = darkColorScheme(primary = highlight, surface = surface)) {
                Column(
                    modifier = Modifier.fillMaxSize().background(background)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 22.dp, vertical = 28.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    Text("SPEAKER / PC AUDIO", color = highlight,
                        fontSize = 13.sp, fontWeight = FontWeight.Bold)
                    Text("เปลี่ยนมือถือ\nเป็นลำโพงคอม", color = Color.White,
                        fontSize = 29.sp, fontWeight = FontWeight.Bold, lineHeight = 36.sp)
                    Text("รับเสียง Windows ผ่าน USB หรือ Wi-Fi", color = Color(0xFFB0C4D9))
                    Card(colors = CardDefaults.cardColors(containerColor = surface)) {
                        Column(Modifier.fillMaxWidth().padding(18.dp),
                            verticalArrangement = Arrangement.spacedBy(14.dp)) {
                            Text("สถานะ: " + status,
                                color = if (connected) highlight else Color(0xFFCCD9EA),
                                fontSize = 14.sp)
                            OutlinedTextField(
                                value = host, onValueChange = { host = it.trim() },
                                singleLine = true, label = { Text("IP คอมพิวเตอร์") },
                                placeholder = { Text("เช่น 192.168.42.100") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            OutlinedTextField(
                                value = pin,
                                onValueChange = { s -> pin = s.filter(Char::isDigit).take(6) },
                                singleLine = true, label = { Text("PIN 6 หลักจากคอม") },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                                modifier = Modifier.fillMaxWidth()
                            )
                            Button(
                                onClick = {
                                    if (connected || connecting) {
                                        startService(Intent(this@MainActivity, StreamService::class.java).apply {
                                            action = StreamService.ACTION_STOP
                                        })
                                        connected = false
                                        connecting = false
                                        status = "หยุดเชื่อมต่อแล้ว"
                                    } else if (host.isBlank() || pin.length != 6) {
                                        status = "กรุณากรอก IP และ PIN 6 หลัก"
                                    } else {
                                        prefs.edit().putString("host", host).apply()
                                        connecting = true
                                        status = "กำลังเชื่อมต่อ..."
                                        startForegroundService(
                                            Intent(this@MainActivity, StreamService::class.java).apply {
                                                action = StreamService.ACTION_CONNECT
                                                putExtra(StreamService.EXTRA_IP, host)
                                                putExtra(StreamService.EXTRA_PIN, pin)
                                            }
                                        )
                                    }
                                },
                                modifier = Modifier.fillMaxWidth().height(52.dp)
                            ) {
                                Text(if (connected || connecting) "ตัดการเชื่อมต่อ" else "เชื่อมต่อคอมพิวเตอร์",
                                    color = background, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                    Text("ระดับเสียงบนมือถือ", color = Color.White, fontWeight = FontWeight.Medium)
                    Slider(value = gain, onValueChange = {
                        gain = it
                        if (connected) startService(
                            Intent(this@MainActivity, StreamService::class.java).apply {
                                action = StreamService.ACTION_VOLUME
                                putExtra(StreamService.EXTRA_VOLUME, it)
                            })
                    })
                    Text("วิธีใช้", color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                    Text("1. เปิด Speaker-Windows.exe บนคอม\n" +
                        "2. เสียบ USB และเปิด USB Tethering บนมือถือ (หรือใช้ Wi-Fi เดียวกัน)\n" +
                        "3. กรอก IP และ PIN จากหน้าจอคอม\n" +
                        "4. กดเชื่อมต่อ จากนั้นเปิดเสียงบน Windows",
                        color = Color(0xFFB0C4D9), lineHeight = 24.sp)
                    Text("ใช้เฉพาะเครือข่ายส่วนตัว • เสียงไม่เข้ารหัส • ยังไม่รองรับ Bluetooth",
                        color = Color(0xFF8499B4), fontSize = 12.sp)
                }
            }
        }
    }
}
