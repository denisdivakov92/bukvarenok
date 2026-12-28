package com.denis.bukvarenok;

import android.widget.Toast;
import com.getcapacitor.BridgeActivity;

/* Защита от случайного выхода: дети постоянно закрывают приложение кнопкой
   «назад». Теперь выход только по ДВОЙНОМУ нажатию «назад» в течение 2 секунд —
   случайный одиночный тап лишь показывает подсказку и приложение не закрывает. */
public class MainActivity extends BridgeActivity {
    private long lastBackPress = 0;

    @Override
    public void onBackPressed() {
        long now = System.currentTimeMillis();
        if (now - lastBackPress < 2000) {
            super.onBackPressed();   // второе нажатие подряд — выходим
        } else {
            lastBackPress = now;
            Toast.makeText(this, "Нажми «назад» ещё раз, чтобы выйти", Toast.LENGTH_SHORT).show();
        }
    }
}
