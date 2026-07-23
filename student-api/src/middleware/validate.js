const { body, param, validationResult } = require('express-validator');

const handleValidation = (req, res, next) => {
  const errors = validationResult(req);
  if (!errors.isEmpty()) {
    return res.status(400).json({ errors: errors.array().map((e) => ({ field: e.path, message: e.msg })) });
  }
  next();
};

const mongoId = param('id').isMongoId().withMessage('ID inválido');

const studentBody = [
  body('nombre')
    .trim()
    .notEmpty().withMessage('El nombre es obligatorio')
    .isLength({ min: 2, max: 100 }).withMessage('El nombre debe tener entre 2 y 100 caracteres'),

  body('email')
    .trim()
    .notEmpty().withMessage('El email es obligatorio')
    .isEmail().withMessage('Formato de email inválido')
    .normalizeEmail(),

  body('programa')
    .trim()
    .notEmpty().withMessage('El programa es obligatorio')
    .isLength({ min: 2, max: 100 }).withMessage('El programa debe tener entre 2 y 100 caracteres'),

  body('fecha')
    .notEmpty().withMessage('La fecha es obligatoria')
    .isISO8601().withMessage('La fecha debe estar en formato ISO 8601 (YYYY-MM-DD)')
    .toDate(),
];

// PUT permite campos parciales: solo valida los campos presentes
const studentBodyPartial = [
  body('nombre')
    .optional()
    .trim()
    .isLength({ min: 2, max: 100 }).withMessage('El nombre debe tener entre 2 y 100 caracteres'),

  body('email')
    .optional()
    .trim()
    .isEmail().withMessage('Formato de email inválido')
    .normalizeEmail(),

  body('programa')
    .optional()
    .trim()
    .isLength({ min: 2, max: 100 }).withMessage('El programa debe tener entre 2 y 100 caracteres'),

  body('fecha')
    .optional()
    .isISO8601().withMessage('La fecha debe estar en formato ISO 8601 (YYYY-MM-DD)')
    .toDate(),
];

module.exports = { handleValidation, mongoId, studentBody, studentBodyPartial };
