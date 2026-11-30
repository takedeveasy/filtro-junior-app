plugins { id("com.android.application"); kotlin("android") }
android { namespace = "es.nerea.gastos"; compileSdk = 34; buildFeatures { compose = true } }
dependencies {
  implementation("androidx.compose.ui:ui:1.6.0")
  implementation("androidx.compose.material3:material3:1.2.0")
  testImplementation("junit:junit:4.13.2")
}
