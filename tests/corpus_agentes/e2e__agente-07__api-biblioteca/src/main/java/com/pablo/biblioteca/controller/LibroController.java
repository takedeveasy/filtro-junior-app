package com.pablo.biblioteca.controller;

import com.pablo.biblioteca.model.Libro;
import com.pablo.biblioteca.service.LibroService;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/libros")
public class LibroController {

    private final LibroService service;

    public LibroController(LibroService service) {
        this.service = service;
    }

    @GetMapping
    public List<Libro> listar() {
        return service.listar();
    }

    @GetMapping("/buscar")
    public List<Libro> buscar(@RequestParam String titulo) {
        return service.buscarPorTitulo(titulo);
    }

    @PostMapping
    public Libro crear(@RequestBody Libro libro) {
        return service.guardar(libro);
    }
}
