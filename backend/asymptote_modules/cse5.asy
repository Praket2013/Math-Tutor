pen pathpen = black;

// Return a grid picture with the requested number of unit cells.
picture grid(int columns, int rows)
{
    picture result;
    pen gridPen = gray(0.8) + linewidth(0.4);

    for (int x = 0; x <= columns; ++x)
        draw(result, (x, 0)--(x, rows), gridPen);
    for (int y = 0; y <= rows; ++y)
        draw(result, (0, y)--(columns, y), gridPen);

    return result;
}

// Draw a path using the module's shared path pen.
void D(path figure)
{
    draw(figure, pathpen);
}

// Place a math-formatted point label and return its coordinates for reuse.
pair MP(string text, pair position, pair direction=NE)
{
    label("$" + text + "$", position, direction);
    return position;
}

// Return the crossing point of two paths.
pair IP(path first, path second)
{
    return intersectionpoint(first, second);
}
