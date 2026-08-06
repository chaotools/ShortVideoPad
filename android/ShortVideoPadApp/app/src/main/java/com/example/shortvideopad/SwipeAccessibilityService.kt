package com.example.shortvideopad

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Context
import android.graphics.Path
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.accessibility.AccessibilityEvent

class SwipeAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        private var instance: SwipeAccessibilityService? = null

        fun testSwipe(up: Boolean) {
            instance?.performSwipe(up)
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var lastCommand = 0

    private val bleListener: (Int) -> Unit = { cmd ->
        mainHandler.post { handleCommand(cmd) }
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        BleService.commandListener = bleListener
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) = Unit

    override fun onInterrupt() = Unit

    override fun onDestroy() {
        if (BleService.commandListener === bleListener) {
            BleService.commandListener = null
        }
        if (instance === this) {
            instance = null
        }
        super.onDestroy()
    }

    private fun handleCommand(cmd: Int) {
        when (cmd) {
            BleService.CMD_NEXT -> {
                performSwipe(up = true)
                lastCommand = cmd
                vibrate()
            }
            BleService.CMD_PREV -> {
                performSwipe(up = false)
                lastCommand = cmd
                vibrate()
            }
            BleService.CMD_UNDO -> {
                // 撤销：与上一次翻页方向相反
                performSwipe(up = lastCommand != BleService.CMD_NEXT)
            }
        }
    }

    private fun performSwipe(up: Boolean) {
        val metrics = resources.displayMetrics
        val w = metrics.widthPixels.toFloat()
        val h = metrics.heightPixels.toFloat()
        val fromY = if (up) h * 0.80f else h * 0.20f
        val toY = if (up) h * 0.20f else h * 0.80f
        val path = Path().apply {
            moveTo(w * 0.5f, fromY)
            lineTo(w * 0.5f, toY)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 200)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    private fun vibrate() {
        val vibrator = getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
        if (Build.VERSION.SDK_INT >= 26) {
            vibrator.vibrate(
                VibrationEffect.createOneShot(60, VibrationEffect.DEFAULT_AMPLITUDE)
            )
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(60)
        }
    }
}
