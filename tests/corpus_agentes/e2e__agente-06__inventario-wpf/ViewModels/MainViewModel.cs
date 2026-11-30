using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using Inventario.Datos;
using Inventario.Modelos;

namespace Inventario.ViewModels;

public class MainViewModel : INotifyPropertyChanged
{
    private readonly ProductoRepositorio _repo;
    private string _nuevoNombre = "";
    private Producto? _seleccionado;

    public MainViewModel(ProductoRepositorio repo)
    {
        _repo = repo;
        Productos = new ObservableCollection<Producto>(_repo.ObtenerTodos());
        AñadirCommand = new RelayCommand(_ => Añadir(), _ => !string.IsNullOrWhiteSpace(NuevoNombre));
    }

    public ObservableCollection<Producto> Productos { get; }
    public ICommand AñadirCommand { get; }

    public string NuevoNombre
    {
        get => _nuevoNombre;
        set { _nuevoNombre = value; OnPropertyChanged(); }
    }

    public Producto? Seleccionado
    {
        get => _seleccionado;
        set { _seleccionado = value; OnPropertyChanged(); }
    }

    private void Añadir()
    {
        Productos.Add(new Producto { Nombre = NuevoNombre, Cantidad = 0 });
        NuevoNombre = "";
    }

    public event PropertyChangedEventHandler? PropertyChanged;
    private void OnPropertyChanged([CallerMemberName] string? nombre = null) =>
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nombre));
}

public class RelayCommand : ICommand
{
    private readonly Action<object?> _ejecutar;
    private readonly Predicate<object?> _puede;

    public RelayCommand(Action<object?> ejecutar, Predicate<object?> puede)
    {
        _ejecutar = ejecutar;
        _puede = puede;
    }

    public event EventHandler? CanExecuteChanged;
    public bool CanExecute(object? parameter) => _puede(parameter);
    public void Execute(object? parameter) => _ejecutar(parameter);
}
