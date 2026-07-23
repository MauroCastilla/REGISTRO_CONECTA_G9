const mongoose = require('mongoose');

const studentSchema = new mongoose.Schema(
  {
    nombre: {
      type: String,
      required: [true, 'El nombre es obligatorio'],
      trim: true,
    },
    email: {
      type: String,
      required: [true, 'El email es obligatorio'],
      unique: true,
      lowercase: true,
      trim: true,
      match: [/^\S+@\S+\.\S+$/, 'Formato de email inválido'],
    },
    programa: {
      type: String,
      required: [true, 'El programa es obligatorio'],
      trim: true,
    },
    fecha: {
      type: Date,
      required: [true, 'La fecha es obligatoria'],
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model('Student', studentSchema);
