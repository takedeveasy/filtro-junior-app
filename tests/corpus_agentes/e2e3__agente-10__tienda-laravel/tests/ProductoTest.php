<?php
use PHPUnit\Framework\TestCase;
class ProductoTest extends TestCase {
  /** @dataProvider precios */
  public function testPrecio($a, $b) { $this->assertEquals($a, $b); }
  public static function precios() { return [[1,1],[2,2],[3,3],[4,4],[5,5]]; }
}
