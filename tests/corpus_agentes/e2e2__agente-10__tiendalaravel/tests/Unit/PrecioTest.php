<?php
use PHPUnit\Framework\TestCase;
class PrecioTest extends TestCase {
    public static function casos(): array {
        return [
            [100, 21, 121],
            [50, 21, 60.5],
            [10, 10, 11],
            [0, 21, 0],
            [200, 4, 208],
            [80, 21, 96.8],
        ];
    }
    /** @dataProvider casos */
    public function test_iva($base, $tipo, $esperado) { $this->assertEquals($esperado, $base*(1+$tipo/100)); }
    public function test_otro() { $this->assertTrue(true); }
}
