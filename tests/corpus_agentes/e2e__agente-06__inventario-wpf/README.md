# Inventario

App de escritorio en WPF (.NET 8) para llevar el inventario de un pequeño taller: añadir productos y ver las cantidades.

Hecha con MVVM. Tiene 5 tests unitarios con xUnit en `tests/`.

## Capturas

![Pantalla principal](docs/captura-principal.png)

## Instalar

Descarga el instalador desde [Releases](https://github.com/sergio-dev/inventario-wpf/releases).

## Cómo ejecutar

```
dotnet build
dotnet run --project Inventario.csproj
dotnet test
```

Requiere .NET 8 SDK y SQL Server LocalDB.

## Tecnologías

- C# 12, .NET 8, WPF
- MVVM (ViewModels sin código en la vista)
- xUnit
