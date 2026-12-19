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
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.NetworkInterface
import kotlin.concurrent.thread

private val deep = Color(0xFF101827)
private val panel = Color(0xFF1B2A3D)
private val mint = Color(0xFF75E2C0)

class MainActivity : ComponentActivity() {
    private data class Found(val host:String,val deviceId:String)
    @Volatile private var discoveryActive = false
    private var discoveryThread: Thread? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if(Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS),1)
        }
        val prefs = getSharedPreferences("connection",MODE_PRIVATE)
        setContent {
            var host by remember { mutableStateOf(prefs.getString("host","").orEmpty()) }
            var deviceId by remember { mutableStateOf(prefs.getString("device_id","").orEmpty()) }
            var pin by remember { mutableStateOf("") }
            var auto by remember { mutableStateOf(prefs.getBoolean("auto_connect",true)) }
            var gain by remember { mutableFloatStateOf(0.85f) }
            var status by remember { mutableStateOf(StreamService.lastStatus) }
            var connected by remember { mutableStateOf(StreamService.isConnected) }
            var connecting by remember { mutableStateOf(StreamService.isConnecting) }
            var searching by remember { mutableStateOf(false) }
            val paired = prefs.getString("device_key","").orEmpty().length == 64 &&
                deviceId == prefs.getString("device_id","").orEmpty()

            fun connect() {
                if (host.isBlank()) {
                    status="ไม่พบคอม • เปิด Speaker บน Windows ก่อน"
                    return
                }
                if (!paired && pin.length != 6) {
                    status="ครั้งแรกต้องกรอก PIN จากหน้าต่าง Windows"
                    return
                }
                if (connected || connecting) return
                connecting=true
                status="กำลังเชื่อมต่อ..."
                startForegroundService(Intent(this@MainActivity,StreamService::class.java).apply {
                    action=StreamService.ACTION_CONNECT
                    putExtra(StreamService.EXTRA_IP,host)
                    putExtra(StreamService.EXTRA_PIN,pin)
                    putExtra(StreamService.EXTRA_ID,deviceId)
                })
            }

            fun search() {
                if(searching) return
                searching=true
                status="กำลังค้นหาคอมผ่าน USB / Wi-Fi..."
                thread(name="SpeakerDiscovery",isDaemon=true) {
                    val found=discover()
                    runOnUiThread {
                        searching=false
                        if(found==null) {
                            if(!connected && !connecting) status="ไม่พบคอม • ตรวจสอบ USB Tethering / Wi-Fi"
                        } else {
                            host=found.host
                            deviceId=found.deviceId
                            prefs.edit().putString("host",host).apply()
                            status=if (found.deviceId == prefs.getString("device_id","") &&
                                prefs.getString("device_key","").orEmpty().length == 64)
                                "พบคอมที่เคยจับคู่แล้ว" else "พบคอมแล้ว • ใส่ PIN เพื่อจับคู่ครั้งแรก"
                            if (auto && !StreamService.isConnected && !StreamService.isConnecting &&
                                found.deviceId == prefs.getString("device_id","") &&
                                prefs.getString("device_key","").orEmpty().length == 64) connect()
                        }
                    }
                }
            }

            DisposableEffect(Unit) {
                val receiver=object:BroadcastReceiver() {
                    override fun onReceive(context:Context?,intent:Intent?) {
                        status=intent?.getStringExtra(StreamService.EXTRA_MESSAGE) ?: return
                        connected=intent.getBooleanExtra(StreamService.EXTRA_CONNECTED,false)
                        connecting=StreamService.isConnecting
                    }
                }
                val filter=IntentFilter(StreamService.ACTION_STATUS)
                if(Build.VERSION.SDK_INT>=33) registerReceiver(receiver,filter,Context.RECEIVER_NOT_EXPORTED)
                else {
                    @Suppress("DEPRECATION")
                    registerReceiver(receiver,filter)
                }
                onDispose { unregisterReceiver(receiver) }
            }

            LaunchedEffect(auto,connected,connecting) {
                if(auto && !connected && !connecting) {
                    while(!StreamService.isConnected && !StreamService.isConnecting) {
                        search()
                        kotlinx.coroutines.delay(6000)
                    }
                }
            }
            MaterialTheme(colorScheme=darkColorScheme(primary=mint,surface=panel)) {
                Column(
                    Modifier.fillMaxSize().background(deep)
                        .verticalScroll(rememberScrollState()).padding(22.dp),
                    verticalArrangement=Arrangement.spacedBy(17.dp)
                ) {
                    Spacer(Modifier.height(4.dp))
                    Text("SPEAKER",color=mint,fontWeight=FontWeight.Bold,fontSize=13.sp)
                    Text("ลำโพงมือถือ\nสำหรับคอมพิวเตอร์",fontSize=29.sp,
                        fontWeight=FontWeight.Bold,color=Color.White,lineHeight=36.sp)
                    Text("USB • Wi-Fi • ค้นหาอัตโนมัติ",color=Color(0xFFBDCAD9))
                    Card(colors=CardDefaults.cardColors(containerColor=panel)) {
                        Column(Modifier.fillMaxWidth().padding(18.dp),
                            verticalArrangement=Arrangement.spacedBy(13.dp)) {
                            Text("สถานะ",fontWeight=FontWeight.Bold,color=mint)
                            Text(status,color=Color.White)
                            if (host.isNotBlank()) Text("พบคอม: $host",
                                color=Color(0xFFAEC5DD))
                            if(paired) Text("✓ คอมเครื่องนี้จับคู่แล้ว",
                                color=mint)
                            Button(
                                modifier=Modifier.fillMaxWidth().height(50.dp),
                                onClick={search()},enabled=!searching) {
                                Text(if(searching)"กำลังค้นหา..." else "ค้นหาคอมพิวเตอร์")
                            }
                            if (!paired) {
                                OutlinedTextField(
                                    value=pin,onValueChange={pin=it.filter(Char::isDigit).take(6)},
                                    label={Text("PIN 6 หลัก (เฉพาะครั้งแรก)")},
                                    keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.NumberPassword),
                                    singleLine=true,modifier=Modifier.fillMaxWidth()
                                )
                            }
                            OutlinedButton(
                                modifier=Modifier.fillMaxWidth().height(50.dp),
                                onClick={
                                    if (connected || connecting) {
                                        startService(Intent(this@MainActivity,StreamService::class.java).apply {
                                            action=StreamService.ACTION_STOP
                                        })
                                        connected=false
                                        connecting=false
                                    } else connect()
                                }
                            ) {
                                Text(if(connected||connecting)"ตัดการเชื่อมต่อ" else
                                    if(paired) "เชื่อมต่อคอมที่จับคู่แล้ว" else "จับคู่และเชื่อมต่อ")
                            }
                            Row(Modifier.fillMaxWidth(),
                                horizontalArrangement=Arrangement.SpaceBetween) {
                                Text("เชื่อมต่ออัตโนมัติ",color=Color.White)
                                Switch(checked=auto,onCheckedChange={
                                    auto=it
                                    prefs.edit().putBoolean("auto_connect",it).apply()
                                })
                            }
                        }
                    }
                    Text("ระดับเสียง",color=Color.White,fontWeight=FontWeight.Bold)
                    Slider(value=gain,onValueChange={
                        gain=it
                        if(connected) startService(Intent(this@MainActivity,StreamService::class.java).apply {
                            action=StreamService.ACTION_VOLUME
                            putExtra(StreamService.EXTRA_VOLUME,it)
                        })
                    })
                    Text("วิธีใช้งาน",fontWeight=FontWeight.Bold,fontSize=18.sp,color=Color.White)
                    Text("1. เปิด Speaker บนคอม\n" +
                        "2. เสียบ USB แล้วเปิดแชร์อินเทอร์เน็ตผ่าน USB บนมือถือ\n" +
                        "3. เปิดแอปนี้ ระบบจะค้นหาคอมให้\n" +
                        "4. ครั้งแรกกรอก PIN จากคอม หลังจากนั้นไม่ต้องกรอกอีก",
                        color=Color(0xFFBDCAD9),lineHeight=24.sp)
                    Text("ต้องเปิด USB Tethering เอง • ใช้เฉพาะเครือข่ายส่วนตัว • เสียงไม่เข้ารหัส",
                        fontSize=12.sp,color=Color(0xFF94A9C4))
                }
            }
        }
    }

    private fun discover():Found? {
        val targets=linkedSetOf("255.255.255.255")
        try {
            val interfaces=NetworkInterface.getNetworkInterfaces()
            while(interfaces.hasMoreElements()) {
                val iface=interfaces.nextElement()
                if(!iface.isUp || iface.isLoopback) continue
                for(address in iface.interfaceAddresses) {
                    val broadcast=address.broadcast
                    if (broadcast != null) targets.add(broadcast.hostAddress)
                }
            }
        } catch(_:Exception) {}
        try {
            DatagramSocket().use { socket ->
                socket.broadcast=true
                socket.soTimeout=650
                val bytes="SPEAKER_DISCOVER_1".toByteArray(Charsets.US_ASCII)
                for(target in targets) {
                    try { socket.send(DatagramPacket(bytes,bytes.size,
                        InetAddress.getByName(target),48751)) } catch(_:Exception) {}
                }
                val buffer=ByteArray(160)
                repeat(4) {
                    try {
                        val result=DatagramPacket(buffer,buffer.size)
                        socket.receive(result)
                        val reply=String(result.data,0,result.length,Charsets.US_ASCII)
                        if(reply.startsWith("SPEAKER_FOUND_1 ")) {
                            val id=reply.removePrefix("SPEAKER_FOUND_1 ").trim()
                            if(id.matches(Regex("[a-f0-9]{32}"))) {
                                return Found(result.address.hostAddress,id)
                            }
                        }
                    } catch(_:java.net.SocketTimeoutException) {
                        return null
                    }
                }
            }
        } catch(_:Exception) {}
        return null
    }
}
