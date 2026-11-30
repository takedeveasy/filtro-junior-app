using Inventario.Datos;
using Inventario.Modelos;
using Inventario.ViewModels;
using Xunit;

namespace Inventario.Tests;

public class MainViewModelTests
{
    [Fact]
    public void AñadirCommand_NoSePuedeEjecutarConNombreVacio()
    {
        var vm = new MainViewModel(new ProductoRepositorioFalso());
        Assert.False(vm.AñadirCommand.CanExecute(null));
    }

    [Fact]
    public void Añadir_AgregaProductoYLimpiaNombre()
    {
        var vm = new MainViewModel(new ProductoRepositorioFalso());
        vm.NuevoNombre = "Tornillo";
        vm.AñadirCommand.Execute(null);
        Assert.Equal(3, vm.Productos.Count);
        Assert.Equal("", vm.NuevoNombre);
    }

    [Fact]
    public void Constructor_CargaProductosDelRepositorio()
    {
        var vm = new MainViewModel(new ProductoRepositorioFalso());
        Assert.Equal(2, vm.Productos.Count);
    }

    [Fact]
    public void NuevoNombre_NotificaCambio()
    {
        var vm = new MainViewModel(new ProductoRepositorioFalso());
        var notificado = false;
        vm.PropertyChanged += (_, e) => notificado = e.PropertyName == nameof(MainViewModel.NuevoNombre);
        vm.NuevoNombre = "x";
        Assert.True(notificado);
    }

    [Fact]
    public void Seleccionado_GuardaElProductoElegido()
    {
        var vm = new MainViewModel(new ProductoRepositorioFalso());
        var p = vm.Productos[0];
        vm.Seleccionado = p;
        Assert.Same(p, vm.Seleccionado);
    }

    private class ProductoRepositorioFalso : ProductoRepositorio
    {
        public new List<Producto> ObtenerTodos() => new()
        {
            new Producto { Id = 1, Nombre = "Martillo", Cantidad = 3 },
            new Producto { Id = 2, Nombre = "Clavo", Cantidad = 100 }
        };
    }
}
