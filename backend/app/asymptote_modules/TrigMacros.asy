import graph;

// Draw labeled coordinate axes with trigonometric tick intervals and cropped bounds.
void trig_axes(real xmin, real xmax, real ymin, real ymax,
               real xstep, real ystep)
{
    limits((xmin, ymin), (xmax, ymax), Crop);
    xaxis("$x$", YZero, xmin, xmax, currentpen,
          Ticks(Step=xstep, extend=true), Arrow);
    yaxis("$y$", XZero, ymin, ymax, currentpen,
          Ticks(Label(""), Step=ystep, extend=true), Arrow);
}

// Existing diagrams may call this hook; it currently leaves axis labels unchanged.
void rm_trig_labels(real xmin, real xmax, real step)
{
}

// Draw a unit-spaced Cartesian grid and labeled axes over the requested bounds.
void rr_cartesian_axes(real xmin, real xmax, real ymin, real ymax)
{
    limits((xmin, ymin), (xmax, ymax), Crop);
    for (int x = ceil(xmin); x <= floor(xmax); ++x)
        draw((x, ymin)--(x, ymax), gray(0.85) + linewidth(0.4));
    for (int y = ceil(ymin); y <= floor(ymax); ++y)
        draw((xmin, y)--(xmax, y), gray(0.85) + linewidth(0.4));

    xaxis("$x$", YZero, xmin, xmax, currentpen,
          Ticks(Step=1, extend=true), Arrow);
    yaxis("$y$", XZero, ymin, ymax, currentpen,
          Ticks(Step=1, extend=true), Arrow);
}
