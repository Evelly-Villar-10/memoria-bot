# Como gerar o APK do Jogo da Memória

O jogo já é um site publicado (https://memoria-bot.onrender.com) e agora também é
um **PWA** (tem `manifest.webmanifest`, ícones e service worker). Por isso o jeito
mais simples de virar APK é um app Android que apenas **abre o site** (WebView).

## Opção A — Android Studio (a que o professor citou)

1. Instale o **Android Studio** e abra **New Project → Empty Views Activity**
   (linguagem Kotlin, nome `Memoria`, *Minimum SDK* 24).
2. Em `app/src/main/AndroidManifest.xml`, antes de `<application>`, adicione:

   ```xml
   <uses-permission android:name="android.permission.INTERNET" />
   ```

3. Em `app/src/main/res/layout/activity_main.xml`, deixe só um WebView:

   ```xml
   <?xml version="1.0" encoding="utf-8"?>
   <WebView xmlns:android="http://schemas.android.com/apk/res/android"
       android:id="@+id/webview"
       android:layout_width="match_parent"
       android:layout_height="match_parent" />
   ```

4. Em `MainActivity.kt`:

   ```kotlin
   package com.example.memoria

   import android.os.Bundle
   import android.webkit.WebView
   import android.webkit.WebViewClient
   import androidx.activity.OnBackPressedCallback
   import androidx.appcompat.app.AppCompatActivity

   class MainActivity : AppCompatActivity() {
       override fun onCreate(savedInstanceState: Bundle?) {
           super.onCreate(savedInstanceState)
           setContentView(R.layout.activity_main)

           val web = findViewById<WebView>(R.id.webview)
           web.settings.javaScriptEnabled = true     // o jogo usa JavaScript
           web.settings.domStorageEnabled = true
           web.webViewClient = WebViewClient()        // abre links dentro do app
           web.loadUrl("https://memoria-bot.onrender.com")

           onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
               override fun handleOnBackPressed() {
                   if (web.canGoBack()) web.goBack() else finish()
               }
           })
       }
   }
   ```

   (Ajuste `package` para o que o Android Studio criou no seu projeto.)

5. Gere o APK: **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
   O arquivo fica em `app/build/outputs/apk/debug/app-debug.apk`.

## Testar no BlueStacks

1. Abra o BlueStacks e arraste o `app-debug.apk` para dentro da janela
   (ou use **Instalar APK** na barra lateral).
2. O ícone do app aparece na tela inicial do BlueStacks. Abra e jogue.

## Opção B — PWABuilder (sem escrever código)

1. Acesse https://www.pwabuilder.com e cole `https://memoria-bot.onrender.com`.
2. Ele lê o `manifest.webmanifest` e o service worker; escolha **Android** e baixe o pacote.

## Dicas

- O Render (plano grátis) "dorme" depois de um tempo sem acessos: o primeiro
  carregamento pode demorar ~1 minuto. Abra o site antes de apresentar.
- Para o app funcionar, o site precisa estar no ar com as novas versões (faça o deploy).
