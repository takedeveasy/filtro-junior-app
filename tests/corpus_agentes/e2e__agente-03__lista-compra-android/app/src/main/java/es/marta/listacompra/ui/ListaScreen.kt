package es.marta.listacompra.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class Producto(val nombre: String, val comprado: Boolean = false)

@Composable
fun ListaScreen() {
    val productos = remember { mutableStateListOf<Producto>() }
    var texto by remember { mutableStateOf("") }

    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Text(text = "Mi lista de la compra", style = androidx.compose.material3.MaterialTheme.typography.headlineSmall)

        Row(
            modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = texto,
                onValueChange = { texto = it },
                label = { Text("Producto") },
                modifier = Modifier.weight(1f)
            )
            Button(onClick = {
                if (texto.isNotBlank()) {
                    productos.add(Producto(texto.trim()))
                    texto = ""
                }
            }) {
                Text("Añadir")
            }
        }

        LazyColumn {
            items(productos.size) { index ->
                val producto = productos[index]
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Checkbox(
                        checked = producto.comprado,
                        onCheckedChange = { productos[index] = producto.copy(comprado = it) }
                    )
                    Text(text = producto.nombre)
                }
            }
        }
    }
}
