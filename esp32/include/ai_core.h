// TinyML core: features and inference. Plain C++, so a laptop test can compare it
// with Python (ai/test_model.py). Must match ai/features.py.
#pragma once
#include <math.h>
#include "model.h"

constexpr int AI_WINDOW = 30;          // 30 samples, one every 2 s = 60 s
constexpr float AI_PERIOD_MIN = 2.0f / 60.0f;

struct Sample { float t, h, mist; };

// Least-squares slope in units per minute.
inline float slopePerMin(const Sample* w, float Sample::*field) {
  float sxy = 0, sxx = 0;
  for (int i = 0; i < AI_WINDOW; i++) {
    float x = (i - (AI_WINDOW - 1) / 2.0f) * AI_PERIOD_MIN;
    sxy += x * (w[i].*field);
    sxx += x * x;
  }
  return sxy / sxx;
}

// w: AI_WINDOW samples, oldest first.
inline void extractFeatures(const Sample* w, float x[N_IN]) {
  const Sample& last = w[AI_WINDOW - 1];
  float sumH = 0, sumMist = 0;
  for (int i = 0; i < AI_WINDOW; i++) { sumH += w[i].h; sumMist += w[i].mist; }
  float dh = 0;                        // humidity change since this misting started
  if (last.mist > 0.5f) {
    int i = AI_WINDOW - 1;
    while (i > 0 && w[i - 1].mist > 0.5f) i--;
    dh = last.h - w[i].h;
  }
  x[0] = last.h;
  x[1] = sumH / AI_WINDOW;
  x[2] = slopePerMin(w, &Sample::h);
  x[3] = last.t;
  x[4] = slopePerMin(w, &Sample::t);
  x[5] = sumMist / AI_WINDOW;
  x[6] = dh;
}

// 7 -> 16 (ReLU) -> 4 (softmax). Returns the best class, fills prob.
inline int infer(const float x[N_IN], float prob[N_OUT]) {
  float hidden[N_HIDDEN];
  for (int j = 0; j < N_HIDDEN; j++) {
    float s = BIAS1[j];
    for (int i = 0; i < N_IN; i++) s += (x[i] - X_MEAN[i]) / X_STD[i] * WEIGHT1[i][j];
    hidden[j] = s > 0 ? s : 0;
  }
  int best = 0;
  for (int k = 0; k < N_OUT; k++) {
    prob[k] = BIAS2[k];
    for (int j = 0; j < N_HIDDEN; j++) prob[k] += hidden[j] * WEIGHT2[j][k];
    if (prob[k] > prob[best]) best = k;
  }
  float top = prob[best], sum = 0;     // subtract the maximum: exp() cannot overflow
  for (int k = 0; k < N_OUT; k++) { prob[k] = expf(prob[k] - top); sum += prob[k]; }
  for (int k = 0; k < N_OUT; k++) prob[k] /= sum;
  return best;
}
