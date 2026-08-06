package com.example.shortvideopad

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity

class MainActivity : AppCompatActivity() {

    private lateinit var statusText: TextView

    private val statusListener: (String) -> Unit = { s ->
        runOnUiThread { statusText.text = s }
    }

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { result ->
        if (result.values.any { it }) {
            startBleService()
        } else {
            Toast.makeText(this, "需要蓝牙权限才能连接触控板", Toast.LENGTH_LONG).show()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        statusText = findViewById(R.id.statusText)
        findViewById<Button>(R.id.connectButton).setOnClickListener { startBleService() }
        findViewById<Button>(R.id.testUpButton).setOnClickListener {
            SwipeAccessibilityService.testSwipe(true)
        }
        findViewById<Button>(R.id.testDownButton).setOnClickListener {
            SwipeAccessibilityService.testSwipe(false)
        }
        findViewById<Button>(R.id.accessibilityButton).setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }

        BleService.statusListener = statusListener
    }

    override fun onDestroy() {
        if (BleService.statusListener === statusListener) {
            BleService.statusListener = null
        }
        super.onDestroy()
    }

    private fun startBleService() {
        val needed = mutableListOf(
            Manifest.permission.BLUETOOTH_SCAN,
            Manifest.permission.BLUETOOTH_CONNECT
        )
        if (Build.VERSION.SDK_INT >= 33) {
            needed.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        val missing = needed.filter {
            checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED
        }
        if (missing.isNotEmpty()) {
            permissionLauncher.launch(missing.toTypedArray())
        } else {
            val intent = Intent(this, BleService::class.java)
                .setAction(BleService.ACTION_START)
            if (Build.VERSION.SDK_INT >= 26) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
        }
    }
}
