
### 150 personajes apartados (solo parentescos y muertes): 450 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0.815 | [0.780; 0.852] | 0.811 | 0.863 | 0.770 | 0.813 |
| mDeBERTa sin ajustar | 0.561 | [0.518; 0.606] | 0.562 | 0.661 | 0.479 | 0.543 |
| Qwen3-1.7B sin LoRA | 0.176 | [0.167; 0.190] | 0.338 | 0.026 | 0.000 | 0.502 |
| Qwen3-1.7B + LoRA | 0.846 | [0.809; 0.880] | 0.851 | 0.881 | 0.760 | 0.896 |
| Control: LoRA sin ver el fragmento | 0.426 | [0.390; 0.461] | 0.427 | 0.457 | 0.374 | 0.448 |

LoRA menos qwen3:8b, prompt que compara el detalle: +0.030 [-0.017; +0.076].

### Pares reales (etiquetas de tres revisores automáticos): 192 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0.868 | [0.818; 0.911] | 0.875 | 0.886 | 0.819 | 0.900 |
| mDeBERTa sin ajustar | 0.602 | [0.534; 0.665] | 0.599 | 0.688 | 0.484 | 0.635 |
| Qwen3-1.7B sin LoRA | 0.255 | [0.221; 0.302] | 0.562 | 0.048 | 0.000 | 0.718 |
| Qwen3-1.7B + LoRA | 0.800 | [0.734; 0.859] | 0.844 | 0.800 | 0.684 | 0.915 |
| Control: LoRA sin ver el fragmento | 0.173 | [0.134; 0.214] | 0.245 | 0.338 | 0.000 | 0.182 |

LoRA menos qwen3:8b, prompt que compara el detalle: -0.069 [-0.134; -0.006].

### VitaminC (público, inglés, no es de mitología): 600 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0.716 | [0.682; 0.751] | 0.717 | 0.746 | 0.735 | 0.668 |
| mDeBERTa sin ajustar | 0.693 | [0.655; 0.730] | 0.697 | 0.753 | 0.691 | 0.634 |
| Qwen3-1.7B sin LoRA | 0.295 | [0.258; 0.332] | 0.397 | 0.243 | 0.121 | 0.522 |
| Qwen3-1.7B + LoRA | 0.731 | [0.697; 0.765] | 0.733 | 0.790 | 0.676 | 0.728 |
| Control: LoRA sin ver el fragmento | 0.452 | [0.410; 0.490] | 0.477 | 0.299 | 0.498 | 0.561 |

LoRA menos qwen3:8b, prompt que compara el detalle: +0.015 [-0.026; +0.057].

### Tiempo de respuesta (segundos)

| Sistema | Un par (mediana) | Un par (p95) | Cinco fragmentos |
|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 1.494 | 3.963 | 10.261 |
| mDeBERTa sin ajustar | 0.058 | 0.214 | 0.225 |
| Qwen3-1.7B + LoRA | 0.197 | 0.289 | 0.776 |
