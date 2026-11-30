<?php
class ProductoRepo {
  public function buscar($nombre) {
    $r = mysqli_query($this->db, "SELECT * FROM productos WHERE nombre = '" . $nombre . "'");
    return $r;
  }
}
