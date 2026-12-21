# A damped oscillator

A spring starts at $A=4$ cm and loses amplitude at a rate of \(\lambda=0.35\,\mathrm{s}^{-1}\).
With angular frequency $\omega=2\pi\,\mathrm{rad\,s^{-1}}$, it completes one cycle each second.

## Displacement over time

$$
x(t) = A e^{-\lambda t}\cos(\omega t),
\qquad t_{1/2} = \frac{\ln 2}{\lambda} \approx 1.98\,\mathrm{s}.
\tag{1}
$$

![The dashed curves bound the displacement. After two seconds the amplitude is about 2 cm.](figures/displacement.png){width=96%}

## Velocity and phase

Differentiating the displacement gives the velocity $v(t)$. Eliminating the oscillating terms recovers the envelope, which shrinks continuously even when the spring crosses its rest position.

\[
\begin{aligned}
v(t) &= -A e^{-\lambda t}\left[\lambda\cos(\omega t)+\omega\sin(\omega t)\right],\\[2pt]
\sqrt{x(t)^2+\left(\frac{v(t)+\lambda x(t)}{\omega}\right)^2}
     &= A e^{-\lambda t}.
\end{aligned}
\tag{2}
\]

![The trajectory spirals inward. The markers show the state at the end of each full cycle.](figures/phase.pdf){width=90%}
