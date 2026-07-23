const express = require('express');
const router = express.Router();
const Student = require('../models/Student');
const { handleValidation, mongoId, studentBody, studentBodyPartial } = require('../middleware/validate');

// GET /api/students
router.get('/', async (req, res) => {
  const students = await Student.find().sort({ createdAt: -1 });
  res.json(students);
});

// GET /api/students/:id
router.get('/:id', mongoId, handleValidation, async (req, res) => {
  const student = await Student.findById(req.params.id);
  if (!student) return res.status(404).json({ error: 'Estudiante no encontrado' });
  res.json(student);
});

// POST /api/students
router.post('/', studentBody, handleValidation, async (req, res) => {
  const { nombre, email, programa, fecha } = req.body;
  const student = await Student.create({ nombre, email, programa, fecha });
  res.status(201).json(student);
});

// PUT /api/students/:id
router.put('/:id', mongoId, studentBodyPartial, handleValidation, async (req, res) => {
  const { nombre, email, programa, fecha } = req.body;
  const student = await Student.findByIdAndUpdate(
    req.params.id,
    { nombre, email, programa, fecha },
    { new: true, runValidators: true }
  );
  if (!student) return res.status(404).json({ error: 'Estudiante no encontrado' });
  res.json(student);
});

// DELETE /api/students/:id
router.delete('/:id', mongoId, handleValidation, async (req, res) => {
  const student = await Student.findByIdAndDelete(req.params.id);
  if (!student) return res.status(404).json({ error: 'Estudiante no encontrado' });
  res.json({ message: 'Estudiante eliminado' });
});

module.exports = router;
