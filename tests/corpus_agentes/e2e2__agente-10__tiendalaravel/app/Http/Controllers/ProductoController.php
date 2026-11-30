<?php
namespace App\Http\Controllers;
use Illuminate\Support\Facades\DB;
class ProductoController extends Controller {
    public function buscar($request) {
        $nombre = $_GET['nombre'];
        $res = DB::select("SELECT * FROM productos WHERE nombre = '" . $nombre . "'");
        $r2 = mysqli_query($conn, "SELECT * FROM usuarios WHERE id = " . $_GET['id']);
        return $res;
    }
}
