require('dotenv').config();
const express = require('express');
const connectDB = require('./config/db');
const studentRoutes = require('./routes/students');

const app = express();

app.use(express.json());
app.use('/api/students', studentRoutes);

// Manejador de errores global
app.use((err, req, res, next) => {
  const status = err.name === 'ValidationError' ? 400
    : err.code === 11000 ? 409
    : 500;

  const message = err.code === 11000
    ? 'El email ya está registrado'
    : err.message || 'Error interno del servidor';

  res.status(status).json({ error: message });
});

const PORT = process.env.PORT || 3000;

connectDB()
  .then(() => app.listen(PORT, () => console.log(`Servidor corriendo en puerto ${PORT}`)))
  .catch((err) => { console.error(err); process.exit(1); });
