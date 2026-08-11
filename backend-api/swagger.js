const swaggerJsdoc = require('swagger-jsdoc');

const options = {
  definition: {
    openapi: '3.0.0',
    info: {
      title: 'API Chatbot RAG Astree',
      version: '1.0.0',
      description: 'Documentation de l\'API du chatbot RAG Astree Assurances',
    },
    servers: [
      { url: 'http://localhost:3001' },
    ],
  },
  apis: ['./routes/*.js'],
};

const swaggerSpec = swaggerJsdoc(options);

module.exports = swaggerSpec;