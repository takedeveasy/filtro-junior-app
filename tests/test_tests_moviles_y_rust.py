"""Cuarta ronda con agentes: XCTest (Swift), `_test.dart` (Dart) y los `#[test]` dentro de `src/` (Rust) no se reconocían como tests."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ayudas import resultado
from test_entrevista import w

from filtro_junior.modulos.repo.repo import borrar_temporal

SWIFT = """import XCTest
@testable import Recetas

final class RecetaTests: XCTestCase {
    func testTitulo() { XCTAssertEqual(Receta(titulo: "a").titulo, "a") }
    func testSinIngredientes() {
        XCTAssertTrue(Receta(titulo: "a").ingredientes.isEmpty)
    }
    func testOrden() { XCTAssertLessThan(1, 2) }
}
"""
DART = """import 'package:flutter_test/flutter_test.dart';

void main() {
  test('racha empieza en cero', () {
    expect(Habito('a').racha, 0);
  });
  testWidgets('pinta el titulo', (tester) async {
    expect(find.text('a'), findsOneWidget);
  });
}
"""
RUST = """pub fn suma(a: i32, b: i32) -> i32 { a + b }

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn suma_basica() { assert_eq!(suma(1, 2), 3); }

    #[test]
    fn suma_negativa() { assert_eq!(suma(-1, -2), -3); }

    #[test]
    fn suma_cero() { assert_eq!(suma(0, 0), 0); }
}
"""


class TestTestsFueraDeLaWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def tests(self):
        h, _ = resultado(self.tmp, "tests")
        return h

    def casos(self, h):
        return int(re.search(r"(\d+) casos?", h.detalle).group(1))

    def test_xctest_de_swift(self):
        w(self.tmp, "Package.swift", "// swift-tools-version:5.9\n")
        w(self.tmp, "Sources/Recetas/Receta.swift", "struct Receta { var titulo: String; var ingredientes: [String] = [] }\n")
        w(self.tmp, "Tests/RecetasTests/RecetaTests.swift", SWIFT)
        h = self.tests()
        self.assertNotEqual("falla", h.estado, h.detalle)
        self.assertEqual(3, self.casos(h))

    def test_xctest_en_la_carpeta_de_un_proyecto_de_xcode(self):
        w(self.tmp, "Recetas/Receta.swift", "struct Receta { var titulo: String }\n")
        w(self.tmp, "RecetasTests/RecetaTests.swift", SWIFT)
        self.assertNotEqual("falla", self.tests().estado)

    def test_tests_de_dart_y_flutter(self):
        w(self.tmp, "pubspec.yaml", "name: habitos\n")
        w(self.tmp, "lib/habito.dart", "class Habito { Habito(this.nombre); final String nombre; int racha = 0; }\n")
        w(self.tmp, "test/habito_test.dart", DART)
        h = self.tests()
        self.assertNotEqual("falla", h.estado, h.detalle)
        self.assertEqual(2, self.casos(h))

    def test_tests_de_rust_dentro_de_src(self):
        w(self.tmp, "Cargo.toml", '[package]\nname = "gastos"\nversion = "0.1.0"\n')
        w(self.tmp, "src/lib.rs", RUST)
        w(self.tmp, "src/main.rs", "fn main() { println!(\"hola\"); }\n")
        h = self.tests()
        self.assertNotEqual("falla", h.estado, h.detalle)
        self.assertEqual(3, self.casos(h))

    def test_rust_suma_los_de_src_y_los_de_tests(self):
        w(self.tmp, "Cargo.toml", '[package]\nname = "gastos"\nversion = "0.1.0"\n')
        w(self.tmp, "src/lib.rs", RUST)
        w(self.tmp, "tests/integracion.rs", "#[test]\nfn arranca() { assert!(true); }\n")
        self.assertEqual(4, self.casos(self.tests()))

    def test_un_repo_sin_tests_sigue_sin_tests(self):
        w(self.tmp, "Cargo.toml", '[package]\nname = "gastos"\nversion = "0.1.0"\n')
        w(self.tmp, "src/main.rs", "fn main() { println!(\"hola\"); }\n")
        self.assertEqual("falla", self.tests().estado)
        # una función que se llama `test` pero no es un test tampoco cuenta
        w(self.tmp, "src/util.rs", "pub fn testea(x: i32) -> i32 { x }\n")
        self.assertEqual("falla", self.tests().estado)

    def test_linter_de_flutter_y_de_swift(self):
        w(self.tmp, "pubspec.yaml", "name: habitos\n")
        w(self.tmp, "analysis_options.yaml", "include: package:flutter_lints/flutter.yaml\n")
        h, _ = resultado(self.tmp, "linter")
        self.assertEqual("ok", h.estado, h.detalle)
        otro = Path(tempfile.mkdtemp())
        try:
            w(otro, "Package.swift", "// swift-tools-version:5.9\n")
            w(otro, ".swiftlint.yml", "disabled_rules: []\n")
            h, _ = resultado(otro, "linter")
            self.assertEqual("ok", h.estado, h.detalle)
        finally:
            borrar_temporal(Path(otro))


if __name__ == "__main__":
    unittest.main()
