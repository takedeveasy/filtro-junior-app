const express=require('express');const app=express();app.get('/t',(q,r)=>r.json([]));module.exports=app;
