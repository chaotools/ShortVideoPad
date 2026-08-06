package com.example.shortvideopad

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.ParcelUuid
import androidx.core.app.NotificationCompat
import java.util.UUID

class BleService : Service() {

    companion object {
        const val ACTION_START = "com.example.shortvideopad.START"
        const val ACTION_STOP = "com.example.shortvideopad.STOP"

        const val SERVICE_UUID = "6a3c1000-2f5a-4f1e-9a8c-1d2e3f4a5b6c"
        const val CHAR_CMD_UUID = "6a3c1001-2f5a-4f1e-9a8c-1d2e3f4a5b6c"
        const val CCCD_UUID = "00002902-0000-1000-8000-00805f9b34fb"

        const val CMD_NEXT = 0x01
        const val CMD_PREV = 0x02
        const val CMD_UNDO = 0x03

        @Volatile
        var statusListener: ((String) -> Unit)? = null

        @Volatile
        var commandListener: ((Int) -> Unit)? = null
    }

    private val handler = Handler(Looper.getMainLooper())
    private var gatt: BluetoothGatt? = null
    private var adapter: BluetoothAdapter? = null
    private var scanning = false

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForeground()
        when (intent?.action) {
            ACTION_STOP -> {
                stopSelf()
                return START_NOT_STICKY
            }
            else -> startScan()
        }
        return START_STICKY
    }

    private fun startForeground() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel("ble", "触控板服务", NotificationManager.IMPORTANCE_LOW)
        )
        val notification: Notification = NotificationCompat.Builder(this, "ble")
            .setSmallIcon(R.drawable.ic_stat_pad)
            .setContentTitle("短视频触控板")
            .setContentText("正在等待触控板连接…")
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        } else {
            startForeground(1, notification)
        }
    }

    private fun startScan() {
        if (scanning) return
        val a = try {
            BluetoothAdapter.getDefaultAdapter()
        } catch (e: Exception) {
            null
        }
        if (a == null) {
            statusListener?.invoke("此设备不支持蓝牙")
            return
        }
        if (!a.isEnabled) {
            statusListener?.invoke("请先打开蓝牙开关")
            return
        }
        adapter = a
        scanning = true
        statusListener?.invoke("正在搜索 ShortVideoPad…")

        val filter = ScanFilter.Builder()
            .setServiceUuid(ParcelUuid(UUID.fromString(SERVICE_UUID)))
            .build()
        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()
        try {
            a.bluetoothLeScanner?.startScan(listOf(filter), settings, scanCallback)
                ?: run {
                    scanning = false
                    statusListener?.invoke("BLE 扫描不可用")
                }
        } catch (e: SecurityException) {
            scanning = false
            statusListener?.invoke("缺少蓝牙权限，请在系统设置中授权")
        } catch (e: Exception) {
            scanning = false
            statusListener?.invoke("扫描失败：${e.message}")
        }
    }

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            if (!scanning) return
            scanning = false
            adapter?.bluetoothLeScanner?.stopScan(this)
            val name = result.device.name ?: result.device.address
            statusListener?.invoke("发现 $name，正在连接…")
            connect(result.device)
        }

        override fun onScanFailed(errorCode: Int) {
            scanning = false
            statusListener?.invoke("扫描失败（错误码 $errorCode），请重试")
        }
    }

    private fun connect(device: BluetoothDevice) {
        try {
            gatt?.close()
            gatt = device.connectGatt(this, false, gattCallback)
        } catch (e: SecurityException) {
            statusListener?.invoke("缺少蓝牙权限")
        }
    }

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            when (newState) {
                BluetoothProfile.STATE_CONNECTED -> {
                    statusListener?.invoke("已连接，正在读取服务…")
                    g.discoverServices()
                }
                BluetoothProfile.STATE_DISCONNECTED -> {
                    statusListener?.invoke("连接断开，30 秒后自动重连…")
                    g.close()
                    if (gatt === g) gatt = null
                    handler.postDelayed({ startScan() }, 30_000)
                }
            }
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                statusListener?.invoke("服务发现失败")
                return
            }
            val svc = g.getService(UUID.fromString(SERVICE_UUID))
            if (svc == null) {
                statusListener?.invoke("未找到触控板服务")
                return
            }
            val ch = svc.getCharacteristic(UUID.fromString(CHAR_CMD_UUID))
            if (ch == null) {
                statusListener?.invoke("未找到命令特征")
                return
            }
            g.setCharacteristicNotification(ch, true)
            val cccd = ch.getDescriptor(UUID.fromString(CCCD_UUID))
            if (cccd != null) {
                cccd.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                g.writeDescriptor(cccd)
            }
            statusListener?.invoke("就绪：轻触实体触控板即可操作")
        }

        @Deprecated("Deprecated in Java")
        override fun onCharacteristicChanged(
            g: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic
        ) {
            handleNotify(characteristic.value)
        }

        override fun onCharacteristicChanged(
            g: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            value: ByteArray
        ) {
            handleNotify(value)
        }
    }

    private fun handleNotify(value: ByteArray) {
        if (value.isEmpty()) return
        val cmd = value[0].toInt() and 0xFF
        commandListener?.invoke(cmd)
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        scanning = false
        try {
            adapter?.bluetoothLeScanner?.stopScan(scanCallback)
        } catch (_: Exception) {
        }
        try {
            gatt?.close()
        } catch (_: Exception) {
        }
        gatt = null
        statusListener = null
        commandListener = null
        super.onDestroy()
    }
}
