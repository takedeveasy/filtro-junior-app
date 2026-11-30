plugins { id("com.android.application"); kotlin("android") }
android { namespace = "es.laura.tareas"; compileSdk = 34; buildFeatures { compose = true } }
dependencies {
  implementation("androidx.compose.ui:ui:1.6.8")
  implementation("androidx.compose.material3:material3:1.2.1")
  implementation("androidx.room:room-runtime:2.6.1")
  testImplementation("junit:junit:4.13.2")
}
